#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from ast import literal_eval
from asyncio import sleep
from collections import OrderedDict
from functools import partial
from html import escape
from math import ceil
from os import environ, getcwd, path as ospath
from re import sub as re_sub
from time import time

from aiofiles.os import makedirs, path as aiopath, remove as aioremove
from dotenv import dotenv_values, load_dotenv
from PIL import Image
from pyrogram import Client
from pyrogram.filters import command, create, regex
from pyrogram.handlers import CallbackQueryHandler, MessageHandler

import config as bot_state
from config import (
    API_HASH,
    API_ID,
    DATABASE_URL,
    Interval,
    MAX_SPLIT_SIZE,
    bot,
    categories_dict,
    config_dict,
    download_dict,
    list_drives_dict,
    status_reply_dict_lock,
    user_data,
)
from admin_vip import (
    get_user_plan_details,
    is_owner_or_sudo,
    is_premium_user,
    resolve_owner_url,
)
from database import DbManger
from helpers import (
    BotCommands,
    ButtonMaker,
    CustomFilters,
    auto_delete_message,
    deleteMessage,
    download_image_url,
    editMessage,
    enforce_force_sub,
    get_readable_file_size,
    is_url,
    new_task,
    new_thread,
    send_log_channel_msg,
    sendMessage,
    setInterval,
    sync_to_async,
    update_all_messages,
    update_user_ldata,
)
from uploader import GoogleDriveHelper

bset_handler_dict = {}
uset_handler_dict = {}

_TICK = "✅"
_CROSS = "❌"

# ============================================================================
# 1. ADMIN BOT SETTINGS (/bsetting & /botsetting)
# ============================================================================

def _save_jpeg_sync(src_path, dst_path):
    with Image.open(src_path) as img:
        img.convert("RGB").save(dst_path, "JPEG")


START = 0
default_values = {
    "AUTO_DELETE_SECONDS": 60,
    "STATUS_UPDATE_INTERVAL": 6,
    "STATUS_LIMIT": 5,
    "CAPTION_FONT": "code",
    "FREE_DAILY_LIMIT": 10,
    "FREE_USER_COOLDOWN": 60,
    "USER_MAX_TASKS": 1,
    "BOT_MAX_TASKS": 15,
}
bool_vars = [
    "UPLOAD_AS_DOC",
    "SEND_TO_PM",
    "SMART_VIDEO_SPLIT",
    "FAST_DOWNLOAD",
    "PREMIUM_MODE",
    "BLOCK_ILLEGAL_CONTENT",
]

BSET_CATEGORIES = {
    "channels": (
        "📢 𝐂ʜᴀɴɴᴇʟs & 𝐀ᴅᴍɪɴs",
        [
            "LOG_CHANNEL",
            "FORCE_SUB_CHANNELS",
            "AUTHORIZED_CHATS",
            "SUDO_USERS",
            "OWNER_USERNAME",
            "BLACKLIST_USERS",
        ],
    ),
    "limits": (
        "👑 𝐕𝐈𝐏 & 𝐓ᴀsᴋ 𝐋ɪᴍɪᴛs",
        [
            "PREMIUM_MODE",
            "FREE_DAILY_LIMIT",
            "FREE_USER_COOLDOWN",
            "USER_MAX_TASKS",
            "BOT_MAX_TASKS",
            "AUTO_DELETE_SECONDS",
        ],
    ),
    "gdrive": (
        "☁️ 𝐆𝐃ʀɪᴠᴇ & 𝐌ᴇᴅɪᴀ",
        [
            "GDRIVE_FOLDER_ID",
            "GDRIVE_INDEX_URL",
            "FAST_DOWNLOAD",
            "SEND_TO_PM",
            "UPLOAD_AS_DOC",
            "SMART_VIDEO_SPLIT",
            "CAPTION_FONT",
        ],
    ),
    "system": (
        "🔐 𝐒ᴇssɪᴏɴ & 𝐒ʏsᴛᴇᴍ",
        [
            "USER_SESSION_STRING",
            "HELPER_BOT_TOKENS",
            "START_IMAGES",
            "STATUS_LIMIT",
            "STATUS_UPDATE_INTERVAL",
            "BLOCK_ILLEGAL_CONTENT",
            "BANNED_KEYWORDS",
        ],
    ),
}

VAR_HELP_INFO = {
    "LOG_CHANNEL": (
        "Channel ID where the bot logs new users, active tasks, VIP updates, and copies uploaded files.\n"
        "• <b>Requirement :</b> Bot (and Owner Session if used) must be an Admin in this channel.\n"
        "• <b>Example :</b> <code>-1001234567890</code>"
    ),
    "FORCE_SUB_CHANNELS": (
        "Channel ID(s) or @usernames that users MUST join before they can use any bot command or menu.\n"
        "• <b>Requirement :</b> Bot must be an Admin in all Force Subscribe channels.\n"
        "• <b>Single Channel :</b> <code>-1001234567890</code>\n"
        "• <b>Multiple Channels :</b> <code>-100111111111 -100222222222</code>"
    ),
    "AUTHORIZED_CHATS": (
        "Group Chat IDs or User IDs explicitly authorized to use the bot.\n"
        "• <b>Format :</b> Space-separated IDs (supports forum topic ID via <code>chat_id:topic_id</code>).\n"
        "• <b>Example :</b> <code>-1001234567890 987654321</code>"
    ),
    "SUDO_USERS": (
        "Telegram User IDs of Co-Admins who can access <code>/bsetting</code>, <code>/vip</code>, <code>/restart</code> & admin tools.\n"
        "• <b>Format :</b> Space-separated numeric User IDs.\n"
        "• <b>Example :</b> <code>123456789 987654321</code>"
    ),
    "OWNER_USERNAME": (
        "Your Telegram Username or Bot Username linked to the <b>👑 Owner</b> & <b>💬 Buy VIP</b> buttons.\n"
        "• <b>Accepted Formats :</b> <code>Sunil_Sharma_2_0_Bot</code> or <code>@Username</code> or <code>https://t.me/Username</code>"
    ),
    "BLACKLIST_USERS": (
        "Banned Telegram User IDs blocked from using any bot command or feature.\n"
        "• <b>Format :</b> Space-separated numeric User IDs.\n"
        "• <b>Example :</b> <code>111222333 444555666</code>"
    ),
    "PREMIUM_MODE": (
        "Controls the Freemium / Paid VIP Membership & Daily Quota system.\n"
        "• <b>ON (True) :</b> Free users get daily quota & 2GB limit; VIP users get 4GB, Batch & Pro tools.\n"
        "• <b>OFF (False) :</b> Unlocks all VIP features & unlimited tasks for everyone."
    ),
    "FREE_DAILY_LIMIT": (
        "Maximum number of files a Free Plan user can save per day (resets daily at 00:00 UTC).\n"
        "• <b>Recommended :</b> <code>10</code>"
    ),
    "FREE_USER_COOLDOWN": (
        "Cooldown wait timer (in seconds) between consecutive tasks for Free Plan users (VIP users have 0s wait).\n"
        "• <b>Example :</b> <code>60</code> (or <code>0</code> to disable wait timer)"
    ),
    "USER_MAX_TASKS": (
        "Maximum number of parallel tasks a single user can run at the same time.\n"
        "• <b>Example :</b> <code>1</code> or <code>2</code>"
    ),
    "BOT_MAX_TASKS": (
        "Maximum total concurrent tasks allowed across the entire bot before new tasks enter queue.\n"
        "• <b>Example :</b> <code>15</code>"
    ),
    "AUTO_DELETE_SECONDS": (
        "Time in seconds before temporary bot alert/prompt messages auto-delete.\n"
        "• <b>Example :</b> <code>60</code> (use <code>-1</code> to disable auto-delete)"
    ),
    "GDRIVE_FOLDER_ID": (
        "Default Google Drive Folder ID (or Folder Link) for <code>/gdrive</code> uploads when a user hasn't set their own.\n"
        "• <b>Example :</b> <code>1A2B3C4D5E6F7G8H9I0J</code>"
    ),
    "GDRIVE_INDEX_URL": (
        "Default Cloudflare Worker / Google Drive Index URL for direct download links.\n"
        "• <b>Example :</b> <code>https://index.example.workers.dev/0:</code>"
    ),
    "FAST_DOWNLOAD": (
        "Enables the High-Speed Pipelined MTProto Media Downloader for maximum download speeds.\n"
        "• <b>Recommended :</b> <code>ON (True)</code>"
    ),
    "SEND_TO_PM": (
        "Automatically delivers completed files directly to the user's Private Chat (Bot PM).\n"
        "• <b>Recommended :</b> <code>ON (True)</code>"
    ),
    "UPLOAD_AS_DOC": (
        "Global default upload mode when a user has not customized their own mode.\n"
        "• <b>OFF (False) :</b> Upload as streamable Video / Media\n"
        "• <b>ON (True) :</b> Upload as raw Document file"
    ),
    "SMART_VIDEO_SPLIT": (
        "Global default splitting mode for large videos exceeding 2GB / 4GB.\n"
        "• <b>ON (True) :</b> FFmpeg Smart Keyframe Video Split (playable video parts)\n"
        "• <b>OFF (False) :</b> Binary Archive Split (<code>.001, .002</code>)"
    ),
    "CAPTION_FONT": (
        "Default HTML text styling applied to file captions.\n"
        "• <b>Options :</b> <code>code</code> (Monospace), <code>b</code> (Bold), <code>i</code> (Italic), <code>u</code> (Underline), <code>s</code> (Strikethrough), <code>spoiler</code>"
    ),
    "USER_SESSION_STRING": (
        "Owner Global Pyrogram v2 User Session String.\n"
        "• <b>Purpose :</b> Enables 4GB Telegram uploads (if account has Telegram Premium) and global restricted channel access.\n"
        "• <b>Tip :</b> Generate safely via <code>/gensession</code> and paste here, then click <b>🔄 Restart Bot</b>."
    ),
    "HELPER_BOT_TOKENS": (
        "Additional Bot Tokens separated by space to multiply parallel download/upload speed and avoid FloodWait.\n"
        "• <b>Requirement :</b> Make all helper bots Admin in your <code>LOG_CHANNEL</code>.\n"
        "• <b>Example :</b> <code>123456:ABC-DEF 789012:GHI-JKL</code>"
    ),
    "START_IMAGES": (
        "Direct Image URL(s) separated by space to display randomly on <code>/start</code>, Home Menu & Settings.\n"
        "• <b>Example :</b> <code>https://telegra.ph/file/example1.jpg https://telegra.ph/file/example2.jpg</code>"
    ),
    "STATUS_LIMIT": (
        "Number of active tasks displayed per page in the live <code>/status</code> progress board.\n"
        "• <b>Recommended :</b> <code>5</code>"
    ),
    "STATUS_UPDATE_INTERVAL": (
        "Refresh interval (in seconds) for updating the live <code>/status</code> progress message.\n"
        "• <b>Recommended :</b> <code>6</code> (keep between 4 and 10 seconds to prevent FloodWait)"
    ),
    "BLOCK_ILLEGAL_CONTENT": (
        "3-Layer Anti-Ban Content Guard that automatically blocks CSAM, 18+ adult content, and prohibited keywords.\n"
        "• <b>Recommended :</b> <code>ON (True)</code>"
    ),
    "BANNED_KEYWORDS": (
        "Custom comma-separated words or channel tags that the bot should refuse to download.\n"
        "• <b>Example :</b> <code>leaked, adult, spamtag</code>"
    ),
}

BSET_QUICK_PRESETS = {
    "CAPTION_FONT": [
        ("💻 code (Mono)", "code"),
        ("🅱️ b (Bold)", "b"),
        ("✒️ i (Italic)", "i"),
        ("📏 u (Underline)", "u"),
        ("🌫️ spoiler", "spoiler"),
    ],
    "FREE_DAILY_LIMIT": [
        ("5 / Day", "5"),
        ("10 / Day", "10"),
        ("20 / Day", "20"),
        ("50 / Day", "50"),
    ],
    "FREE_USER_COOLDOWN": [
        ("⚡ 0s (No Wait)", "0"),
        ("⏱ 30s", "30"),
        ("⏱ 60s", "60"),
        ("⏱ 120s", "120"),
    ],
    "USER_MAX_TASKS": [
        ("1 Task", "1"),
        ("2 Tasks", "2"),
        ("3 Tasks", "3"),
        ("5 Tasks", "5"),
    ],
    "BOT_MAX_TASKS": [
        ("5 Tasks", "5"),
        ("10 Tasks", "10"),
        ("15 Tasks", "15"),
        ("25 Tasks", "25"),
    ],
    "AUTO_DELETE_SECONDS": [
        ("⏱ 30s", "30"),
        ("⏱ 60s", "60"),
        ("⏱ 120s", "120"),
        ("♾️ Disable (-1)", "-1"),
    ],
    "STATUS_LIMIT": [
        ("4 / Page", "4"),
        ("5 / Page", "5"),
        ("8 / Page", "8"),
        ("10 / Page", "10"),
    ],
    "STATUS_UPDATE_INTERVAL": [
        ("⚡ 4s", "4"),
        ("⏱ 6s", "6"),
        ("⏱ 8s", "8"),
        ("⏱ 10s", "10"),
    ],
}


def _find_var_category(key: str) -> str:
    for cat_key, (_, var_list) in BSET_CATEGORIES.items():
        if key in var_list:
            return f"cat_{cat_key}"
    return "var"


def _format_val_preview(key: str, val) -> str:
    if key in bool_vars:
        return "ON ✅" if bool(val) else "OFF ❌"
    if val is None or val == "" or val == []:
        return "Not Set ❌"
    if key in ("USER_SESSION_STRING", "HELPER_BOT_TOKENS", "BOT_TOKEN", "DATABASE_URL"):
        s = str(val).strip()
        return f"Configured ✅ ({s[:8]}...)" if len(s) > 8 else "Configured ✅"
    if isinstance(val, list):
        return f"{len(val)} items ✅" if val else "Not Set ❌"
    s = str(val).strip()
    return (s[:28] + "...") if len(s) > 30 else s


def _get_env_or_cfg(*keys, default=""):
    for k in keys:
        if k in config_dict and config_dict.get(k) is not None and str(config_dict.get(k, "")).strip() != "":
            val = config_dict.get(k)
            if isinstance(val, list):
                return " ".join(str(x) for x in val if str(x).strip())
            return str(val).strip()
    for k in keys:
        v = environ.get(k, "").strip()
        if v:
            return v
    return default


async def _apply_live_config_change(key: str, value):
    config_dict[key] = value
    if isinstance(value, list):
        environ[key] = " ".join(str(x) for x in value if str(x).strip())
    elif value is None:
        environ[key] = ""
    else:
        environ[key] = str(value)

    try:
        setattr(bot_state, key, value)
    except Exception:
        pass

    if key == "STATUS_UPDATE_INTERVAL":
        if len(download_dict) != 0:
            async with status_reply_dict_lock:
                if Interval:
                    Interval[0].cancel()
                    Interval.clear()
                    Interval.append(setInterval(int(value or 6), update_all_messages))
    elif key == "GDRIVE_FOLDER_ID":
        if value:
            list_drives_dict["Main"] = {
                "drive_id": str(value).strip(),
                "index_link": config_dict.get("GDRIVE_INDEX_URL", ""),
            }
            categories_dict["Root"] = {
                "drive_id": str(value).strip(),
                "index_link": config_dict.get("GDRIVE_INDEX_URL", ""),
            }
    elif key == "GDRIVE_INDEX_URL":
        if config_dict.get("GDRIVE_FOLDER_ID"):
            list_drives_dict["Main"] = {
                "drive_id": config_dict["GDRIVE_FOLDER_ID"],
                "index_link": str(value).rstrip("/"),
            }
            categories_dict["Root"] = {
                "drive_id": config_dict["GDRIVE_FOLDER_ID"],
                "index_link": str(value).rstrip("/"),
            }
    elif key == "SUDO_USERS":
        for u_dict in user_data.values():
            if isinstance(u_dict, dict):
                u_dict.pop("is_sudo", None)
        for id_ in str(value or "").replace(",", " ").split():
            if id_.lstrip("-").isdigit():
                user_data.setdefault(int(id_.strip()), {})["is_sudo"] = True
    elif key == "AUTHORIZED_CHATS":
        for id_ in str(value or "").replace(",", " ").split():
            chat_id, *thread_ids = id_.split(":")
            if chat_id.strip().lstrip("-").isdigit():
                c_id = int(chat_id.strip())
                user_data.setdefault(c_id, {})["is_auth"] = True
                if thread_ids:
                    user_data[c_id].setdefault("topic_ids", []).extend(
                        int(t) for t in thread_ids if t.isdigit()
                    )
    elif key == "BLACKLIST_USERS":
        for id_ in str(value or "").replace(",", " ").split():
            if id_.lstrip("-").isdigit():
                user_data.setdefault(int(id_.strip()), {})["is_blacklist"] = True
    elif key == "OWNER_USERNAME":
        clean_u = str(value or "").strip().lstrip("@")
        if clean_u:
            bot_state.bot_cache["owner_tg_url"] = f"https://t.me/{clean_u}"
        else:
            bot_state.bot_cache.pop("owner_tg_url", None)

    if DATABASE_URL:
        await DbManger().update_config({key: value})


async def load_config():
    BOT_TOKEN = _get_env_or_cfg("BOT_TOKEN", default=config_dict.get("BOT_TOKEN", ""))

    raw_api_id = _get_env_or_cfg("API_ID", "TELEGRAM_API")
    API_ID = int(raw_api_id) if str(raw_api_id).lstrip("-").isdigit() else int(config_dict.get("API_ID", 0))

    API_HASH = _get_env_or_cfg("API_HASH", "TELEGRAM_HASH", default=config_dict.get("API_HASH", ""))

    raw_bmax = _get_env_or_cfg("BOT_MAX_TASKS", default="15")
    BOT_MAX_TASKS = int(raw_bmax) if str(raw_bmax).isdigit() else 15

    raw_owner = _get_env_or_cfg("OWNER_ID")
    OWNER_ID = int(raw_owner) if str(raw_owner).lstrip("-").isdigit() else int(config_dict.get("OWNER_ID", 0))

    OWNER_USERNAME = _get_env_or_cfg("OWNER_USERNAME")

    raw_pmode = _get_env_or_cfg("PREMIUM_MODE", default="True")
    PREMIUM_MODE = str(raw_pmode).lower() in ("true", "1", "yes", "on")

    raw_flimit = _get_env_or_cfg("FREE_DAILY_LIMIT", "FREE_DAILY_TASK_LIMIT", default="10")
    FREE_DAILY_LIMIT = int(raw_flimit) if str(raw_flimit).isdigit() else 10

    DATABASE_URL_ENV = _get_env_or_cfg("DATABASE_URL", default=config_dict.get("DATABASE_URL", ""))

    DOWNLOAD_DIR_ENV = f"{ospath.abspath('.')}/downloads/"
    environ["DOWNLOAD_DIR"] = DOWNLOAD_DIR_ENV

    GDRIVE_FOLDER_ID = _get_env_or_cfg("GDRIVE_FOLDER_ID", "GDRIVE_ID")
    GDRIVE_INDEX_URL = _get_env_or_cfg("GDRIVE_INDEX_URL", "INDEX_URL").rstrip("/")

    SUDO_USERS = _get_env_or_cfg("SUDO_USERS")
    if SUDO_USERS:
        for id_ in SUDO_USERS.replace(",", " ").split():
            if id_.lstrip("-").isdigit():
                user_data.setdefault(int(id_.strip()), {})["is_sudo"] = True

    AUTHORIZED_CHATS = _get_env_or_cfg("AUTHORIZED_CHATS")
    if AUTHORIZED_CHATS:
        for id_ in AUTHORIZED_CHATS.replace(",", " ").split():
            chat_id, *thread_ids = id_.split(":")
            if chat_id.strip().lstrip("-").isdigit():
                chat_id = int(chat_id.strip())
                user_data.setdefault(chat_id, {"is_auth": True})
                if thread_ids:
                    user_data[chat_id].setdefault("topic_ids", []).extend(
                        map(int, thread_ids)
                    )

    BLACKLIST_USERS = _get_env_or_cfg("BLACKLIST_USERS")
    if BLACKLIST_USERS:
        for id_ in BLACKLIST_USERS.replace(",", " ").split():
            if id_.lstrip("-").isdigit():
                user_data.setdefault(int(id_.strip()), {})["is_blacklist"] = True

    raw_autodel = _get_env_or_cfg("AUTO_DELETE_SECONDS", "AUTO_DELETE_MESSAGE_DURATION", default="60")
    AUTO_DELETE_SECONDS = int(raw_autodel) if str(raw_autodel).lstrip("-").isdigit() else 60

    USER_SESSION_STRING = _get_env_or_cfg("USER_SESSION_STRING")

    raw_st_int = _get_env_or_cfg("STATUS_UPDATE_INTERVAL", default="6")
    STATUS_UPDATE_INTERVAL_ENV = int(raw_st_int) if str(raw_st_int).isdigit() else 6
    if len(download_dict) != 0:
        async with status_reply_dict_lock:
            if Interval:
                Interval[0].cancel()
                Interval.clear()
                Interval.append(
                    setInterval(STATUS_UPDATE_INTERVAL_ENV, update_all_messages)
                )

    raw_st_lim = _get_env_or_cfg("STATUS_LIMIT", default="5")
    STATUS_LIMIT = int(raw_st_lim) if str(raw_st_lim).isdigit() else 5

    raw_as_doc = _get_env_or_cfg("UPLOAD_AS_DOC", "AS_DOCUMENT", default="False")
    UPLOAD_AS_DOC = str(raw_as_doc).lower() in ("true", "1", "yes", "on")

    raw_msplit = _get_env_or_cfg("SMART_VIDEO_SPLIT", "MEDIA_SPLIT", default="True")
    SMART_VIDEO_SPLIT = str(raw_msplit).lower() not in ("false", "0", "no", "off")

    FORCE_SUB_CHANNELS = _get_env_or_cfg("FORCE_SUB_CHANNELS", "FSUB_IDS")

    raw_umax = _get_env_or_cfg("USER_MAX_TASKS", default="1")
    USER_MAX_TASKS = int(raw_umax) if str(raw_umax).isdigit() else 1

    raw_cooldown = _get_env_or_cfg("FREE_USER_COOLDOWN", "USER_TIME_INTERVAL", default="60")
    FREE_USER_COOLDOWN = int(raw_cooldown) if str(raw_cooldown).isdigit() else 60

    raw_pm = _get_env_or_cfg("SEND_TO_PM", "BOT_PM", default="True")
    SEND_TO_PM = str(raw_pm).lower() not in ("false", "0", "no", "off")

    CAPTION_FONT = _get_env_or_cfg("CAPTION_FONT", "CAP_FONT", default="code").lower()
    if CAPTION_FONT.strip() not in ["", "b", "i", "u", "s", "spoiler", "code"]:
        CAPTION_FONT = "code"

    raw_imgs = _get_env_or_cfg("START_IMAGES", "IMAGES")
    START_IMAGES = (
        (
            raw_imgs.replace("'", "")
            .replace('"', "")
            .replace("[", "")
            .replace("]", "")
            .replace(",", "")
        ).split()
        if raw_imgs
        else []
    )

    raw_fast = _get_env_or_cfg("FAST_DOWNLOAD", "FAST_TG_DOWNLOAD", default="True")
    FAST_DOWNLOAD = str(raw_fast).lower() not in ("false", "0", "no", "off")

    HELPER_BOT_TOKENS = _get_env_or_cfg("HELPER_BOT_TOKENS", "MULTI_BOT_TOKENS", "ADDITIONAL_BOT_TOKENS")

    raw_log_ch = _get_env_or_cfg("LOG_CHANNEL", "BIN_CHANNEL", "LEECH_LOG_ID")
    if not raw_log_ch:
        LOG_CHANNEL = ""
    else:
        try:
            LOG_CHANNEL = int(str(raw_log_ch).split()[0].split(":")[0])
        except Exception:
            LOG_CHANNEL = ""

    raw_block = _get_env_or_cfg("BLOCK_ILLEGAL_CONTENT", default="True")
    BLOCK_ILLEGAL_CONTENT = str(raw_block).lower() not in ("false", "0", "no", "off")

    BANNED_KEYWORDS = _get_env_or_cfg("BANNED_KEYWORDS")

    config_dict.clear()
    config_dict.update(
        {
            "API_ID": API_ID,
            "API_HASH": API_HASH,
            "AUTHORIZED_CHATS": AUTHORIZED_CHATS,
            "AUTO_DELETE_SECONDS": AUTO_DELETE_SECONDS,
            "BANNED_KEYWORDS": BANNED_KEYWORDS,
            "BLACKLIST_USERS": BLACKLIST_USERS,
            "BLOCK_ILLEGAL_CONTENT": BLOCK_ILLEGAL_CONTENT,
            "BOT_MAX_TASKS": BOT_MAX_TASKS,
            "BOT_TOKEN": BOT_TOKEN,
            "CAPTION_FONT": CAPTION_FONT,
            "DATABASE_URL": DATABASE_URL_ENV,
            "FAST_DOWNLOAD": FAST_DOWNLOAD,
            "FORCE_SUB_CHANNELS": FORCE_SUB_CHANNELS,
            "FREE_DAILY_LIMIT": FREE_DAILY_LIMIT,
            "FREE_USER_COOLDOWN": FREE_USER_COOLDOWN,
            "GDRIVE_FOLDER_ID": GDRIVE_FOLDER_ID,
            "GDRIVE_INDEX_URL": GDRIVE_INDEX_URL,
            "HELPER_BOT_TOKENS": HELPER_BOT_TOKENS,
            "LOG_CHANNEL": LOG_CHANNEL,
            "OWNER_ID": OWNER_ID,
            "OWNER_USERNAME": OWNER_USERNAME,
            "PREMIUM_MODE": PREMIUM_MODE,
            "SEND_TO_PM": SEND_TO_PM,
            "SMART_VIDEO_SPLIT": SMART_VIDEO_SPLIT,
            "START_IMAGES": START_IMAGES,
            "STATUS_LIMIT": STATUS_LIMIT,
            "STATUS_UPDATE_INTERVAL": STATUS_UPDATE_INTERVAL_ENV,
            "SUDO_USERS": SUDO_USERS,
            "UPLOAD_AS_DOC": UPLOAD_AS_DOC,
            "USER_MAX_TASKS": USER_MAX_TASKS,
            "USER_SESSION_STRING": USER_SESSION_STRING,
        }
    )

    if DATABASE_URL_ENV:
        await DbManger().update_config(dict(config_dict))


async def get_buttons(key=None, edit_type=None, edit_mode=None, mess=None):
    buttons = ButtonMaker()
    if key is None:
        prem_on = bool(config_dict.get("PREMIUM_MODE", True))
        fast_on = bool(config_dict.get("FAST_DOWNLOAD", True))
        pm_on = bool(config_dict.get("SEND_TO_PM", True))
        split_on = bool(config_dict.get("SMART_VIDEO_SPLIT", True))
        doc_on = bool(config_dict.get("UPLOAD_AS_DOC", False))
        guard_on = bool(config_dict.get("BLOCK_ILLEGAL_CONTENT", True))

        # 1-Click Quick Toggle Buttons
        buttons.ibutton(
            f"👑 Premium Mode: {'ON ✅' if prem_on else 'OFF ❌'}",
            "botset qtoggle PREMIUM_MODE",
        )
        buttons.ibutton(
            f"⚡ Fast Download: {'ON ✅' if fast_on else 'OFF ❌'}",
            "botset qtoggle FAST_DOWNLOAD",
        )
        buttons.ibutton(
            f"📩 Send to PM: {'ON ✅' if pm_on else 'OFF ❌'}",
            "botset qtoggle SEND_TO_PM",
        )
        buttons.ibutton(
            f"✂️ Smart Split: {'ON ✅' if split_on else 'OFF ❌'}",
            "botset qtoggle SMART_VIDEO_SPLIT",
        )
        buttons.ibutton(
            f"📄 Upload Doc: {'ON ✅' if doc_on else 'OFF ❌'}",
            "botset qtoggle UPLOAD_AS_DOC",
        )
        buttons.ibutton(
            f"🛡️ Safety Guard: {'ON ✅' if guard_on else 'OFF ❌'}",
            "botset qtoggle BLOCK_ILLEGAL_CONTENT",
        )

        # Clean Category Buttons
        buttons.ibutton("📢 Channels & Admins", "botset cat_channels")
        buttons.ibutton("👑 VIP & Task Limits", "botset cat_limits")
        buttons.ibutton("☁️ GDrive & Media", "botset cat_gdrive")
        buttons.ibutton("🔐 Session & System", "botset cat_system")
        buttons.ibutton("📋 All Config Variables", "botset var")
        buttons.ibutton("📁 Upload Files (env/token)", "botset private")

        buttons.ibutton("🔄 Restart Bot", "botset restart_now", position="footer")
        buttons.ibutton("❌ Close", "botset close", position="footer")

        msg = (
            "🛠️ <b><u>𝐁ᴏᴛ 𝐒ᴇᴛᴛɪɴɢs 𝐂ᴏɴᴛʀᴏʟ 𝐏ᴀɴᴇʟ</u></b>\n\n"
            f"┎ 👑 <b>𝐏ʀᴇᴍɪᴜᴍ 𝐌ᴏᴅᴇ :</b> <code>{'ENABLED ✅' if prem_on else 'DISABLED ❌'}</code> (Free: <code>{config_dict.get('FREE_DAILY_LIMIT', 10)}/day</code>)\n"
            f"┠ ⚡ <b>𝐅ᴀsᴛ 𝐃ᴏᴡɴʟᴏᴀᴅ :</b> <code>{'ENABLED ✅' if fast_on else 'DISABLED ❌'}</code>\n"
            f"┠ 📩 <b>𝐒ᴇɴᴅ ᴛᴏ 𝐏𝐌 :</b> <code>{'ENABLED ✅' if pm_on else 'DISABLED ❌'}</code>\n"
            f"┠ 📋 <b>𝐋ᴏɢ 𝐂ʜᴀɴɴᴇʟ :</b> <code>{_format_val_preview('LOG_CHANNEL', config_dict.get('LOG_CHANNEL'))}</code>\n"
            f"┠ 📢 <b>𝐅ᴏʀᴄᴇ 𝐒ᴜʙ :</b> <code>{_format_val_preview('FORCE_SUB_CHANNELS', config_dict.get('FORCE_SUB_CHANNELS'))}</code>\n"
            f"┠ ☁️ <b>𝐆𝐃ʀɪᴠᴇ 𝐈𝐃 :</b> <code>{_format_val_preview('GDRIVE_FOLDER_ID', config_dict.get('GDRIVE_FOLDER_ID'))}</code>\n"
            f"┖ 🔐 <b>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ :</b> <code>{_format_val_preview('USER_SESSION_STRING', config_dict.get('USER_SESSION_STRING'))}</code>\n\n"
            "<i>💡 Tap any toggle button to switch ON/OFF instantly, or open a category below to edit values:</i>"
        )
        return msg, buttons.build_menu(b_cols=2, f_cols=2)

    elif key and key.startswith("cat_"):
        cat_id = key.split("_", 1)[1]
        cat_title, var_list = BSET_CATEGORIES.get(cat_id, ("⚙️ Settings", []))
        lines = [f"<b><u>{cat_title}</u></b>\n"]
        for k in var_list:
            v = config_dict.get(k, "")
            lines.append(f"• <b>{k} :</b> <code>{escape(_format_val_preview(k, v))}</code>")
            icon = ("✅ " if config_dict.get(k) else "❌ ") if k in bool_vars else "✏️ "
            buttons.ibutton(f"{icon}{k}", f"botset editvar {k}")
        lines.append("\n<i>👇 Click any variable below to change its value:</i>")
        buttons.ibutton("🔙 Back to Settings", "botset back", position="footer")
        buttons.ibutton("❌ Close", "botset close", position="footer")
        return "\n".join(lines), buttons.build_menu(b_cols=2, f_cols=2)

    elif key == "var":
        hidden_vars = {
            "BOT_TOKEN",
            "API_ID",
            "API_HASH",
            "OWNER_ID",
            "DATABASE_URL",
        }
        od = OrderedDict(sorted(config_dict.items()))
        var_Snapshot = [
            (k, v) for k, v in od.items() if k not in hidden_vars
        ]
        page_slice = var_Snapshot[START : 10 + START]
        lines = [
            f"📋 <b><u>𝐀ʟʟ 𝐂ᴏɴғɪɢ 𝐕ᴀʀɪᴀʙʟᴇs (𝐏ᴀɢᴇ {int(START/10)+1}/{max(1, ceil(len(var_Snapshot)/10))})</u></b>\n"
        ]
        for k, v in page_slice:
            lines.append(f"• <b>{k} :</b> <code>{escape(_format_val_preview(k, v))}</code>")
            icon = ("✅ " if v else "❌ ") if k in bool_vars else "✏️ "
            buttons.ibutton(f"{icon}{k}", f"botset editvar {k}")
        lines.append("\n<i>👇 Click any variable button below to edit it:</i>")
        for x in range(0, len(var_Snapshot), 10):
            page_num = int(x / 10) + 1
            lbl = f"• {page_num} •" if x == START else str(page_num)
            buttons.ibutton(lbl, f"botset start var {x}", position="header")
        buttons.ibutton("🔙 Back to Settings", "botset back", position="footer")
        buttons.ibutton("❌ Close", "botset close", position="footer")
        return "\n".join(lines), buttons.build_menu(b_cols=2, h_cols=5, f_cols=2)

    elif key == "private":
        buttons.ibutton("🔙 Back to Settings", "botset back", position="footer")
        buttons.ibutton("❌ Close", "botset close", position="footer")
        msg = (
            "📁 <b><u>𝐔ᴘʟᴏᴀᴅ 𝐏ʀɪᴠᴀᴛᴇ 𝐂ᴏɴғɪɢ 𝐅ɪʟᴇs</u></b>\n\n"
            "Send any of the following files as a document:\n"
            "• <code>config.env</code> — Bulk update all config variables\n"
            "• <code>token.pickle</code> — Default Google Drive OAuth token\n"
            "• <code>cookies.txt</code> — Default cookies file\n\n"
            "<i>Or send the file name as text to delete it from the bot. (Timeout: 60s)</i>"
        )
        return msg, buttons.build_menu(b_cols=2, f_cols=2)

    elif edit_type == "editvar":
        curr_val = config_dict.get(key, "")
        help_desc = VAR_HELP_INFO.get(key, "Configure this bot variable.")
        back_target = _find_var_category(key)

        if key in ("USER_SESSION_STRING", "HELPER_BOT_TOKENS"):
            disp_val = _format_val_preview(key, curr_val)
        else:
            disp_val = str(curr_val) if curr_val != "" else "None (Empty)"

        msg = (
            f"⚙️ <b><u>𝐄ᴅɪᴛ 𝐕ᴀʀɪᴀʙʟᴇ :</u></b> <code>{key}</code>\n\n"
            f"📌 <b>Current Value :</b> <code>{escape(disp_val)}</code>\n\n"
            f"ℹ️ <b>Description & Guide :</b>\n{help_desc}\n\n"
        )

        if key in [
            "USER_SESSION_STRING",
            "HELPER_BOT_TOKENS",
        ]:
            msg += "⚠️ <i>Note: After updating this variable, click <b>🔄 Restart Bot</b> on the main menu to start the new client session.</i>\n\n"

        if key in bool_vars:
            msg += "👇 <b>Select True (ON) or False (OFF) below:</b>"
            buttons.ibutton("✅ Enable (True)", f"botset boolvar {key} on")
            buttons.ibutton("❌ Disable (False)", f"botset boolvar {key} off")
        else:
            if key in BSET_QUICK_PRESETS:
                msg += "⚡ <b>Tap a Quick Preset below OR send a custom value in chat:</b> <i>(Timeout: 60s)</i>"
                for p_label, p_val in BSET_QUICK_PRESETS[key]:
                    is_active = str(curr_val).strip().lower() == str(p_val).strip().lower()
                    btn_prefix = "✅ " if is_active else ""
                    buttons.ibutton(f"{btn_prefix}{p_label}", f"botset qval {key} {p_val}", position="header")
            else:
                msg += "📤 <b>Send the new value for this variable in chat now!</b> <i>(Timeout: 60s)</i>"
            if key in default_values:
                buttons.ibutton(
                    f"♻️ Reset Default ({default_values[key]})",
                    f"botset resetvar {key}",
                )
            if curr_val != "" and curr_val != []:
                buttons.ibutton("🗑️ Clear / Empty Value", f"botset emptyvar {key}")

        buttons.ibutton("🔙 Back", f"botset back {back_target}", position="footer")
        buttons.ibutton("❌ Close", "botset close", position="footer")
        return msg, buttons.build_menu(b_cols=2, h_cols=2, f_cols=2)

    return "🛠️ Bot Settings", buttons.build_menu(2)


async def update_buttons(message, key=None, edit_type=None, edit_mode=None):
    msg, button = await get_buttons(key, edit_type, edit_mode, message)
    await editMessage(message, msg, button)


async def edit_variable(_, message, pre_message, key):
    bset_handler_dict[message.chat.id] = False
    value = (message.text or "").strip()
    if value.lower() == "true":
        value = True
    elif value.lower() == "false":
        value = False
    elif key == "STATUS_UPDATE_INTERVAL":
        value = int(value) if value.isdigit() else 6
    elif key == "CAPTION_FONT":
        value = value.strip().lower()
        if value not in ["b", "i", "u", "s", "spoiler", "code"]:
            value = "code"
    elif key == "GDRIVE_FOLDER_ID":
        value = (
            GoogleDriveHelper.getIdFromUrl(value)
            if "drive.google.com" in value
            else value.strip()
        )
    elif key == "GDRIVE_INDEX_URL":
        value = value.rstrip("/")
    elif key == "START_IMAGES":
        value = (
            (
                value.replace("'", "")
                .replace('"', "")
                .replace("[", "")
                .replace("]", "")
                .replace(",", "")
            ).split()
            if value
            else []
        )
    elif key == "LOG_CHANNEL":
        try:
            value = int(str(value).split()[0].split(":")[0])
        except Exception:
            value = ""
    elif key == "OWNER_USERNAME":
        for pfx in ("https://t.me/", "http://t.me/", "https://telegram.me/", "http://telegram.me/", "t.me/", "telegram.me/"):
            if value.lower().startswith(pfx):
                value = value[len(pfx):]
                break
        value = value.strip().lstrip("@").split("/")[0].split("?")[0].strip()
    elif key == "USER_SESSION_STRING":
        from admin_vip import clean_session_string
        value = clean_session_string(value)
    elif value.lstrip("-").isdigit() and key not in (
        "FORCE_SUB_CHANNELS",
        "AUTHORIZED_CHATS",
        "SUDO_USERS",
        "BLACKLIST_USERS",
    ):
        value = int(value)

    await _apply_live_config_change(key, value)
    await deleteMessage(message)
    back_target = _find_var_category(key)
    await update_buttons(pre_message, back_target)


async def update_private_file(_, message, pre_message):
    bset_handler_dict[message.chat.id] = False
    if not message.media and (file_name := message.text):
        fn = file_name.rsplit(".zip", 1)[0]
        if await aiopath.isfile(fn) and file_name != "config.env":
            await aioremove(fn)
        if DATABASE_URL:
            await DbManger().update_private_file(fn)
        await deleteMessage(message)
    elif doc := message.document:
        file_name = doc.file_name
        await message.download(file_name=f"{getcwd()}/{file_name}")
        if file_name == "config.env":
            load_dotenv("config.env", override=True)
            for k, v in dotenv_values("config.env").items():
                if v is not None and str(v).strip() != "":
                    config_dict[k] = v
                    environ[k] = str(v)
            await load_config()
            if DATABASE_URL:
                await DbManger().update_deploy_config()
        elif DATABASE_URL:
            await DbManger().update_private_file(file_name)
        await deleteMessage(message)
    await update_buttons(pre_message)


async def bset_event_handler(client, query, pfunc, rfunc, document=False):
    chat_id = query.message.chat.id
    bset_handler_dict[chat_id] = True
    start_time = time()

    async def event_filter(_, __, event):
        user = event.from_user or event.sender_chat
        is_user = bool(user and user.id == query.from_user.id)
        return bool(
            is_user
            and event.chat.id == chat_id
            and (event.text or (event.document and document))
        )

    handler = client.add_handler(
        MessageHandler(pfunc, filters=create(event_filter)), group=-1
    )
    try:
        while bset_handler_dict.get(chat_id, False):
            await sleep(0.5)
            if time() - start_time > 60:
                bset_handler_dict[chat_id] = False
                await rfunc()
    finally:
        client.remove_handler(*handler)


@new_thread
async def edit_bot_settings(client, query):
    data = query.data.split()
    message = query.message
    chat_id = message.chat.id
    action = data[1]

    if action == "close":
        bset_handler_dict[chat_id] = False
        await query.answer()
        await deleteMessage(message)
        await deleteMessage(message.reply_to_message)
    elif action == "back":
        bset_handler_dict[chat_id] = False
        await query.answer()
        key = data[2] if len(data) == 3 else None
        if key is None:
            globals()["START"] = 0
        await update_buttons(message, key)
    elif action == "restart_now":
        bset_handler_dict[chat_id] = False
        await query.answer("🔄 Restarting Bot & Applying Settings...", show_alert=True)
        restart_fn = getattr(bot_state, "restart_bot", None)
        if restart_fn:
            await restart_fn(client, message)
    elif action == "qtoggle":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        new_val = not bool(config_dict.get(var_name, False))
        await _apply_live_config_change(var_name, new_val)
        await query.answer(f"✅ {var_name}: {'ENABLED' if new_val else 'DISABLED'}", show_alert=False)
        await update_buttons(message, None)
    elif action == "qval":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        raw_v = data[3]
        val = int(raw_v) if raw_v.lstrip("-").isdigit() else raw_v
        await _apply_live_config_change(var_name, val)
        await query.answer(f"✅ {var_name} updated to {val}!", show_alert=False)
        await update_buttons(message, _find_var_category(var_name))
    elif action.startswith("cat_") or action in ["var", "private"]:
        bset_handler_dict[chat_id] = False
        await query.answer()
        await update_buttons(message, action)
        if action == "private":
            pfunc = partial(update_private_file, pre_message=message)
            rfunc = partial(update_buttons, message)
            await bset_event_handler(client, query, pfunc, rfunc, True)
    elif action == "resetvar":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        value = default_values.get(var_name, "")
        await _apply_live_config_change(var_name, value)
        await query.answer(f"♻️ {var_name} reset to {value}!", show_alert=True)
        await update_buttons(message, _find_var_category(var_name))
    elif action == "emptyvar":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        empty_val = [] if var_name == "START_IMAGES" else ""
        await _apply_live_config_change(var_name, empty_val)
        await query.answer(f"🗑️ {var_name} cleared!", show_alert=True)
        await update_buttons(message, _find_var_category(var_name))
    elif action == "boolvar":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        value = data[3] == "on"
        await _apply_live_config_change(var_name, value)
        await query.answer(
            f"✅ {var_name} set to {value}!", show_alert=False
        )
        await update_buttons(message, _find_var_category(var_name))
    elif action == "editvar":
        bset_handler_dict[chat_id] = False
        var_name = data[2]
        await query.answer()
        await update_buttons(message, var_name, "editvar", True)
        if var_name in bool_vars:
            return
        pfunc = partial(edit_variable, pre_message=message, key=var_name)
        rfunc = partial(update_buttons, message, _find_var_category(var_name))
        await bset_event_handler(client, query, pfunc, rfunc)
    elif action == "start":
        bset_handler_dict[chat_id] = False
        await query.answer()
        if START != int(data[3]):
            globals()["START"] = int(data[3])
            await update_buttons(message, data[2])


async def bot_settings(_, message):
    bset_handler_dict[message.chat.id] = False
    msg, button = await get_buttons(mess=message)
    globals()["START"] = 0
    await sendMessage(message, msg, button, "IMAGES")


# ============================================================================
# 2. USER SETTINGS (/usetting - 14 PRO FEATURES)
# ============================================================================


def _setting_bool(value):
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in ("true", "1", "yes", "on")


def _parse_user_drive_categories(raw_value):
    parsed = literal_eval(raw_value)
    if not isinstance(parsed, dict):
        raise ValueError("Categories must be a Python dict.")
    cleaned = {}
    for name, value in parsed.items():
        category_name = str(name).strip()
        if not category_name:
            continue
        if isinstance(value, dict):
            raw_drive = str(
                value.get("drive_id") or value.get("id") or ""
            ).strip()
            index_link = str(
                value.get("index_link") or value.get("index") or ""
            ).strip()
        else:
            raw_drive, _, index_link = str(value).partition("|")
            raw_drive = raw_drive.strip()
            index_link = index_link.strip()
        if not raw_drive:
            raise ValueError(f"Missing drive_id for category {category_name}.")
        drive_id = (
            GoogleDriveHelper.getIdFromUrl(raw_drive)
            if "drive.google.com" in raw_drive
            else raw_drive
        )
        cleaned[category_name] = {
            "drive_id": drive_id,
            "index_link": index_link.rstrip("/"),
        }
    return cleaned


def _is_ffmpeg_split(user_dict):
    if "media_split" in user_dict:
        raw_ms = user_dict["media_split"]
        return (
            raw_ms
            if isinstance(raw_ms, bool)
            else str(raw_ms).strip().lower() in ("true", "1", "yes", "on", "ffmpeg")
        )
    raw_ms = config_dict.get("SMART_VIDEO_SPLIT", True)
    return (
        raw_ms
        if isinstance(raw_ms, bool)
        else str(raw_ms).strip().lower() in ("true", "1", "yes", "on", "ffmpeg")
    )


def _get_uset_parent_menu(key: str):
    if key in (
        "thumb",
        "split_size",
        "lcaption",
        "lremname",
        "lprefix",
        "lsuffix",
        "buy_prem",
    ):
        return "normal_menu"
    if key in (
        "usess",
        "auto_rename",
        "lmeta",
        "lattach",
        "lattachment",
        "ldump",
        "gdrive_tools",
    ):
        return "advance_menu"
    return "main"


USET_CAPTION_PRESETS = {
    "pro": (
        "✨ Pro Media Box",
        "🎬 <b>{filename}</b>\n\n"
        "╭───────────────────⋗\n"
        "├• 📦 <b>Size :</b> <code>{size}</code>\n"
        "├• ⏱ <b>Duration :</b> <code>{duration}</code>\n"
        "├• 🎞️ <b>Quality :</b> <code>{quality}</code>\n"
        "├• 🔊 <b>Audio :</b> <code>{audios}</code>\n"
        "├• 💬 <b>Subtitles :</b> <code>{subtitles}</code>\n"
        "╰───────────────────⋗",
    ),
    "minimal": (
        "🎬 Clean Minimal",
        "📁 <b>{filename}</b>\n"
        "📦 <b>Size:</b> <code>{size}</code> | 🎞️ <b>Quality:</b> <code>{quality}</code> | ⏱ <code>{duration}</code>",
    ),
    "compact": (
        "📂 File + Size",
        "<b>{filename}</b>\n💾 <code>{size}</code>",
    ),
}

USET_AR_TEMPLATE_PRESETS = {
    "series": (
        "📺 Series SxxExx",
        "{title} {season}{episode} [{quality}] [{audio}]",
    ),
    "movie": (
        "🎬 Movie (Year)",
        "{title} ({year}) [{quality}] [{audio}]",
    ),
    "compact": (
        "⚡ Clean Compact",
        "{title} S{s}E{e} {quality}",
    ),
}


def _build_filename_preview(user_dict: dict, is_vip: bool = False) -> str:
    sample_base = "[TG-@OldChannel] The.Legend.of.Hanuman.2026.S07E01.1080p.WEB-DL.Hindi"
    sample_ext = ".mkv"
    name_body = sample_base

    raw_ar = user_dict.get("auto_rename", "") if is_vip else ""
    if raw_ar is True:
        raw_ar = "auto"
    ar_fmt = str(user_dict.get("auto_rename_fmt", "") or "").strip()

    if is_vip and raw_ar == "custom" and ar_fmt:
        preview_map = {
            "{title}": "The Legend of Hanuman",
            "{season}": "S07",
            "{episode}": "E01",
            "{s}": "07",
            "{e}": "01",
            "{quality}": "1080p",
            "{audio}": "Hindi",
            "{year}": "2026",
        }
        temp_name = ar_fmt
        for k_var, v_val in preview_map.items():
            temp_name = temp_name.replace(k_var, v_val)
        name_body = temp_name.strip() or "The Legend of Hanuman S07E01 [1080p]"
    elif is_vip and raw_ar == "auto":
        name_body = "The Legend of Hanuman (2026) S07E01 [1080p] [Hindi]"

    rem_rules = str(user_dict.get("lremname", "") or "").strip()
    if rem_rules:
        for rule in rem_rules.split("|"):
            if not rule:
                continue
            if ":" in rule:
                old_w, new_w = rule.split(":", 1)
                if old_w:
                    name_body = name_body.replace(old_w, new_w)
            else:
                name_body = name_body.replace(rule, "")
        name_body = re_sub(r"\s+", " ", name_body).strip()

    prefix_str = str(user_dict.get("lprefix", "") or "")
    suffix_str = str(user_dict.get("lsuffix", "") or "")
    if prefix_str:
        name_body = f"{prefix_str.strip()} {name_body}".strip()
    if suffix_str:
        name_body = f"{name_body} {suffix_str.strip()}".strip()

    return f"{name_body}{sample_ext}"


USET_SUBMENU_HELP = {
    "lprefix": (
        "🏷️ <b><u>𝐅ɪʟᴇɴᴀᴍᴇ 𝐏ʀᴇғɪx</u></b>",
        "Automatically adds your custom text or channel tag at the <b>very beginning</b> of every uploaded filename.",
        "• <code>@MyChannel - </code>\n"
        "• <code>[SSBots] </code>\n"
        "• <code>🎬 @MovieHub_</code>",
        "Send the <b>Prefix Text</b> you want to add at the start of every filename:",
    ),
    "lsuffix": (
        "🔖 <b><u>𝐅ɪʟᴇɴᴀᴍᴇ 𝐒ᴜғғɪx</u></b>",
        "Automatically appends your custom text or tag at the <b>end of the filename</b> (right before the file extension like <code>.mkv</code> or <code>.mp4</code>).",
        "• <code> - @MyChannel</code>\n"
        "• <code> [Joined @SSBots]</code>\n"
        "• <code> x265-HEVC</code>",
        "Send the <b>Suffix Text</b> you want to add before the file extension:",
    ),
    "lremname": (
        "🧹 <b><u>𝐑ᴇᴍᴏᴠᴇ / 𝐑ᴇᴘʟᴀᴄᴇ 𝐖ᴏʀᴅs (𝐑ᴇɴᴀᴍᴇ)</u></b>",
        "Automatically strips unwanted channel tags/words or replaces specific words in filenames before upload.\n\n"
        "📌 <b>How to Format Rules:</b>\n"
        "• Separate multiple rules with <code>|</code> (pipe symbol).\n"
        "• To <b>remove</b> a word: just write the word (e.g. <code>@OldChannel</code>).\n"
        "• To <b>replace</b> a word: write <code>oldword:newword</code>.",
        "• <code>[TG-@OldChannel]|www.spam.com</code> <i>(Removes both tags)</i>\n"
        "• <code>@OldChannel:@MyChannel|.mkv:</code> <i>(Replaces tag)</i>\n"
        "• <code>.: |[SpamTag]|x264:x265</code> <i>(Replaces dots with spaces & updates tag)</i>",
        "Send your <b>Remove / Replace Rules</b> separated by <code>|</code> (e.g. <code>oldword:newword|spamword</code>):",
    ),
    "lcaption": (
        "📝 <b><u>𝐂ᴜsᴛᴏᴍ 𝐂ᴀᴘᴛɪᴏɴs</u></b>",
        "Set a custom HTML-supported caption template for all your uploaded files, or use 1-Click Presets below.\n\n"
        "🧩 <b>Supported Dynamic Variables:</b>\n"
        "• <code>{filename}</code> — Final cleaned filename\n"
        "• <code>{size}</code> — File size (e.g. <code>550.5 MB</code>)\n"
        "• <code>{duration}</code> — Video/Audio length (e.g. <code>00:45:12</code>)\n"
        "• <code>{quality}</code> — Video resolution (e.g. <code>1080p</code>, <code>720p</code>)\n"
        "• <code>{audios}</code> — Audio languages (e.g. <code>Hindi, English</code>)\n"
        "• <code>{subtitles}</code> — Subtitle tracks (e.g. <code>English</code>)\n"
        "• <code>{season}</code> / <code>{episode}</code> / <code>{year}</code> — Parsed media info\n"
        "• <code>{formate}</code> — File extension | <code>{md5_hash}</code> — MD5 checksum",
        "• <code>🎬 &lt;b&gt;{filename}&lt;/b&gt;\n📦 Size: {size} | 🎞️ {quality}\n🔊 Audio: {audios}\n📢 Join: @MyChannel</code>",
        "Send your <b>Custom Caption Template</b> (HTML tags & variables supported):",
    ),
    "ldump": (
        "📢 <b><u>𝐏ᴇʀsᴏɴᴀʟ 𝐃ᴜᴍᴘ 𝐂ʜᴀɴɴᴇʟ (𝐕𝐈𝐏)</u></b>",
        "Automatically forwards a copy of all your completed uploads directly to your own Telegram Channel(s) or Group(s).\n\n"
        "⚠️ <b>Requirement:</b> Add this bot as an <b>Admin</b> (with Post Messages permission) in your Dump Channel first!\n\n"
        "📌 <b>Supported Formats:</b>\n"
        "• <b>Single Channel:</b> <code>-1001234567890</code>\n"
        "• <b>Multiple Named Channels (One per line):</b>\n"
        "  <code>Movies:-1001111111111</code>\n"
        "  <code>Series:-1002222222222</code>",
        "• <code>-1001987654321</code>",
        "Send your <b>Dump Channel ID</b> (starting with <code>-100</code>) or multi-channel list:",
    ),
    "lmeta": (
        "🎞️ <b><u>𝐅ᴀsᴛ 𝐕ɪᴅᴇᴏ/𝐀ᴜᴅɪᴏ 𝐌ᴇᴛᴀᴅᴀᴛᴀ (𝐕𝐈𝐏)</u></b>",
        "Losslessly injects your custom Title, Audio Track Name, Subtitle Track Name, and Artist into video/audio files using fast FFmpeg stream-copy (zero quality loss).\n\n"
        "📌 <b>Two Modes Supported:</b>\n"
        "1️⃣ <b>Simple Mode:</b> Send a single tag (e.g. <code>@MyChannel</code>) to apply across video, audio, and subtitle stream titles.\n"
        "2️⃣ <b>Advanced Mode:</b> Specify individual stream fields separated by <code>|</code>:\n"
        "   <code>title:...|audio:...|subtitle:...|artist:...|comment:...</code>",
        "• Simple: <code>Encoded By @MyChannel</code>\n"
        "• Advanced: <code>title:The Legend of Hanuman|audio:Hindi @MyChannel|subtitle:English @MyChannel|artist:@MyChannel</code>",
        "Send your <b>Metadata Text</b> (Simple tag or <code>title:...|audio:...|subtitle:...</code>):",
    ),
    "lattach": (
        "🖼️ <b><u>𝐀ᴛᴛᴀᴄʜᴍᴇɴᴛ (𝐂ᴏᴠᴇʀ 𝐓ʜᴜᴍʙ ɪɴ 𝐕ɪᴅᴇᴏ 𝐏ʟᴀʏᴇʀ)</u></b>",
        "Embeds your custom image both as the <b>Telegram Video Player Cover</b> and as an internal <b>MKV/MP4 Cover Attachment</b> so media players display your branding.",
        "• Upload any <b>Photo</b> directly in chat\n"
        "• Or send a direct <b>Image URL</b> (<code>https://.../cover.jpg</code>)",
        "Send a <b>Photo</b> or <b>Direct Image URL</b> now to set as your Video Cover Attachment:",
    ),
    "lattachment": (
        "🖼️ <b><u>𝐀ᴛᴛᴀᴄʜᴍᴇɴᴛ (𝐂ᴏᴠᴇʀ 𝐓ʜᴜᴍʙ ɪɴ 𝐕ɪᴅᴇᴏ 𝐏ʟᴀʏᴇʀ)</u></b>",
        "Embeds your custom image both as the <b>Telegram Video Player Cover</b> and as an internal <b>MKV/MP4 Cover Attachment</b> so media players display your branding.",
        "• Upload any <b>Photo</b> directly in chat\n"
        "• Or send a direct <b>Image URL</b> (<code>https://.../cover.jpg</code>)",
        "Send a <b>Photo</b> or <b>Direct Image URL</b> now to set as your Video Cover Attachment:",
    ),
}


async def get_user_settings(from_user, key=None, edit_type=None, edit_mode=None):
    user_id = from_user.id
    name = escape(from_user.first_name or "User")
    buttons = ButtonMaker()
    thumbpath = f"Thumbnails/{user_id}.jpg"
    attachpath = f"Thumbnails/attach_{user_id}.jpg"
    token_pickle = f"tokens/{user_id}.pickle"
    user_dict = user_data.get(user_id, {})

    has_thumb = await aiopath.exists(thumbpath)
    has_attach_file = await aiopath.exists(attachpath)
    has_token_pickle = await aiopath.exists(token_pickle)
    has_usess = bool(user_dict.get("usess", False))
    is_vip = is_owner_or_sudo(user_id) or is_premium_user(user_id)

    as_doc_enabled = (
        _setting_bool(user_dict["as_doc"])
        if "as_doc" in user_dict
        else _setting_bool(config_dict.get("UPLOAD_AS_DOC", False))
    )
    ltype = "DOCUMENT" if as_doc_enabled else "MEDIA"

    equal_splits_enabled = _setting_bool(user_dict.get("equal_splits", False))
    media_group_enabled = _setting_bool(user_dict.get("media_group", False))
    ffmpeg_split_enabled = _is_ffmpeg_split(user_dict)

    max_split = getattr(bot_state, "MAX_SPLIT_SIZE", MAX_SPLIT_SIZE)
    default_split_val = int(max_split)
    custom_split_val = user_dict.get("split_size", False)
    active_split_bytes = (
        min(int(custom_split_val), int(max_split))
        if custom_split_val
        else default_split_val
    )
    split_size_str = get_readable_file_size(active_split_bytes)
    has_custom_split = bool(custom_split_val)

    lprefix = user_dict.get("lprefix") or "None"
    has_lprefix = bool(user_dict.get("lprefix"))

    lsuffix = user_dict.get("lsuffix") or "None"
    has_lsuffix = bool(user_dict.get("lsuffix"))

    lcaption = user_dict.get("lcaption") or "None"
    has_lcaption = bool(user_dict.get("lcaption"))
    auto_cap_enabled = bool(is_vip and user_dict.get("auto_caption", False))

    lremname = user_dict.get("lremname") or "None"
    has_lremname = bool(user_dict.get("lremname"))

    raw_ar = user_dict.get("auto_rename", "") if is_vip else ""
    if raw_ar is True:
        raw_ar = "auto"
    ar_fmt = user_dict.get("auto_rename_fmt", "")
    has_auto_rename = bool(is_vip and raw_ar)
    if not is_vip:
        auto_rename_status = "🔒 VIP Only"
    elif raw_ar == "custom" and ar_fmt:
        auto_rename_status = f"Custom ({escape(ar_fmt)})"
    elif raw_ar:
        auto_rename_status = "Smart Auto (Title + SxxExx + Quality)"
    else:
        auto_rename_status = "Disabled"

    if is_vip:
        ldump_val = user_dict.get("ldump", "")
        has_ldump = bool(ldump_val)
        if isinstance(ldump_val, dict) and ldump_val:
            ldump_str = ", ".join(f"{k}: {v}" for k, v in ldump_val.items())
        else:
            ldump_str = str(ldump_val) if ldump_val else "None"

        lmeta = user_dict.get("lmeta") or "None"
        has_lmeta = bool(user_dict.get("lmeta"))

        lattach = (
            user_dict.get("lattach")
            or user_dict.get("lattachment")
            or "None"
        )
        has_lattach = bool(
            user_dict.get("lattach")
            or user_dict.get("lattachment")
        )
        has_gdrive = bool(
            has_token_pickle
            or user_dict.get("GDRIVE_ID")
            or user_dict.get("INDEX_URL")
            or user_dict.get("DRIVE_CAT")
        )
        up_dest = user_dict.get("upload_dest", "tg")
        up_dest_label = "☁️ Personal GDrive" if up_dest == "gd" else "✈️ Telegram"
    else:
        has_ldump = False
        ldump_str = "🔒 VIP Only"
        has_lmeta = False
        lmeta = "🔒 VIP Only"
        has_lattach = False
        lattach = "🔒 VIP Only"
        has_gdrive = False
        up_dest = "tg"
        up_dest_label = "✈️ Telegram (Max 2GB)"

    plan_info = get_user_plan_details(user_id)
    live_preview = _build_filename_preview(user_dict, is_vip)

    if key is None or key == "main":
        buttons.ibutton(
            "⚙️ 𝐍ᴏʀᴍᴀʟ 𝐒ᴇᴛᴛɪɴɢ",
            f"userset {user_id} normal_menu",
            position="header",
        )
        buttons.ibutton(
            "🚀 𝐀ᴅᴠᴀɴᴄᴇ 𝐒ᴇᴛᴛɪɴɢ",
            f"userset {user_id} advance_menu",
            position="header",
        )
        buttons.ibutton(
            "♻️ 𝐑ᴇsᴇᴛ 𝐀ʟʟ",
            f"userset {user_id} reset_all",
        )
        buttons.ibutton(
            "❌ 𝐂ʟᴏsᴇ",
            f"userset {user_id} close",
            position="footer",
        )

        text = (
            f"⚙️ <b><u>𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs 𝐂ᴏɴᴛʀᴏʟ 𝐏ᴀɴᴇʟ</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 👤 <b>𝐔sᴇʀ :</b> {name} (<code>{user_id}</code>)\n"
            f"├• 💎 <b>𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
            f"├• 📊 <b>𝐐ᴜᴏᴛᴀ :</b> <code>{plan_info['tasks_text']}</code>\n"
            f"├• 📤 <b>𝐔ᴘʟᴏᴀᴅ 𝐌ᴏᴅᴇ :</b> <code>{ltype}</code> → <b>{up_dest_label}</b>\n"
            f"├• 🖼️ <b>𝐓ʜᴜᴍʙɴᴀɪʟ :</b> <code>{'Custom Saved ✅' if has_thumb else 'Default ❌'}</code> | ✂️ <b>𝐒ᴘʟɪᴛ :</b> <code>{split_size_str}</code>\n"
            f"├• 🔐 <b>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ :</b> <code>{'Saved ✅' if has_usess else 'Not Set ❌'}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"🧭 <b><u>𝐌ᴇɴᴜ 𝐆ᴜɪᴅᴇ :</u></b>\n"
            f"• ⚙️ <b>Normal Setting :</b> Upload Mode, Destination, Thumbnail, Split Size, Captions, Rename, Prefix, Suffix & VIP Quota.\n"
            f"• 🚀 <b>Advance Setting :</b> User Session, Auto Caption, Auto Rename, Fast Metadata, Cover Attachment, Dump Channel & Google Drive.\n\n"
            f"<i>👇 Select a settings category below to customize your preferences:</i>"
        )
        return text, buttons.build_menu(b_cols=1, h_cols=2, f_cols=1)

    elif key == "normal_menu":
        doc_icon = "📄" if as_doc_enabled else "🎬"
        buttons.ibutton(
            f"{doc_icon} 𝐔ᴘʟᴏᴀᴅ 𝐀s : {ltype}",
            f"userset {user_id} doc_main",
        )
        buttons.ibutton(
            f"📤 𝐔ᴘʟᴏᴀᴅ 𝐓ᴏ : {'☁️ 𝐆𝐃ʀɪᴠᴇ' if up_dest == 'gd' else '✈️ 𝐓ᴇʟᴇɢʀᴀᴍ'}{' 🔒' if not is_vip else ''}",
            f"userset {user_id} toggle_up_dest",
        )
        buttons.ibutton(
            f"{_TICK if has_thumb else _CROSS} 🖼️ 𝐓ʜᴜᴍʙɴᴀɪʟ",
            f"userset {user_id} thumb",
        )
        buttons.ibutton(
            f"{_TICK if has_custom_split else '⚙️'} ✂️ 𝐒ᴘʟɪᴛ ({split_size_str})",
            f"userset {user_id} split_size",
        )
        buttons.ibutton(
            f"{_TICK if has_lcaption else _CROSS} 📝 𝐂ᴀᴘᴛɪᴏɴs",
            f"userset {user_id} lcaption",
        )
        buttons.ibutton(
            f"{_TICK if has_lremname else _CROSS} 🧹 𝐑ᴇɴᴀᴍᴇ",
            f"userset {user_id} lremname",
        )
        buttons.ibutton(
            f"{_TICK if has_lprefix else _CROSS} 🏷️ 𝐏ʀᴇғɪx",
            f"userset {user_id} lprefix",
        )
        buttons.ibutton(
            f"{_TICK if has_lsuffix else _CROSS} 🔖 𝐒ᴜғғɪx",
            f"userset {user_id} lsuffix",
        )
        buttons.ibutton(
            "👑 𝐐ᴜᴏᴛᴀ / 𝐕𝐈𝐏",
            f"userset {user_id} buy_prem",
            position="l_body",
        )
        buttons.ibutton(
            "🔙 𝐁ᴀᴄᴋ",
            f"userset {user_id} back main",
            position="footer",
        )
        buttons.ibutton(
            "❌ 𝐂ʟᴏsᴇ",
            f"userset {user_id} close",
            position="footer",
        )

        text = (
            f"⚙️ <b><u>𝐍ᴏʀᴍᴀʟ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 👤 <b>𝐔sᴇʀ :</b> {name} (<code>{user_id}</code>)\n"
            f"├• 💎 <b>𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
            f"├• 📊 <b>𝐐ᴜᴏᴛᴀ :</b> <code>{plan_info['tasks_text']}</code>\n"
            f"├• 📤 <b>𝐔ᴘʟᴏᴀᴅ 𝐌ᴏᴅᴇ :</b> <code>{ltype}</code> → <b>{up_dest_label}</b>\n"
            f"├• 🖼️ <b>𝐓ʜᴜᴍʙɴᴀɪʟ :</b> <code>{'Custom Saved ✅' if has_thumb else 'Not Set ❌'}</code>\n"
            f"├• ✂️ <b>𝐒ᴘʟɪᴛ 𝐒ɪᴢᴇ :</b> <code>{split_size_str} ({'FFmpeg' if ffmpeg_split_enabled else 'Binary'})</code>\n"
            f"├• ⚖️ <b>𝐄ǫᴜᴀʟ 𝐒ᴘʟɪᴛs :</b> <code>{'Enabled ✅' if equal_splits_enabled else 'Disabled ❌'}</code> | 🖼️ <b>𝐌ᴇᴅɪᴀ 𝐆ʀᴏᴜᴘ :</b> <code>{'Enabled ✅' if media_group_enabled else 'Disabled ❌'}</code>\n"
            f"├• 📝 <b>𝐂ᴀᴘᴛɪᴏɴs :</b> <code>{escape(str(lcaption)[:35])}</code>\n"
            f"├• 🧹 <b>𝐑ᴇɴᴀᴍᴇ :</b> <code>{escape(str(lremname)[:35])}</code>\n"
            f"├• 🏷️ <b>𝐏ʀᴇғɪx :</b> <code>{escape(str(lprefix))}</code> | 🔖 <b>𝐒ᴜғғɪx :</b> <code>{escape(str(lsuffix))}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"🔍 <b>𝐋ɪᴠᴇ 𝐅ɪʟᴇɴᴀᴍᴇ 𝐏ʀᴇᴠɪᴇᴡ :</b>\n"
            f"<code>{escape(live_preview)}</code>"
        )
        return text, buttons.build_menu(b_cols=2, lb_cols=1, f_cols=2)

    elif key == "advance_menu":
        buttons.ibutton(
            f"{_TICK if has_usess else _CROSS} 🔐 𝐔sᴇʀ 𝐒ᴇssɪᴏɴ",
            f"userset {user_id} usess",
            position="header",
        )
        buttons.ibutton(
            f"{_TICK if auto_cap_enabled else _CROSS} ✨ 𝐀ᴜᴛᴏ 𝐂ᴀᴘᴛɪᴏɴ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} toggle_auto_cap",
        )
        buttons.ibutton(
            f"{_TICK if has_auto_rename else _CROSS} 🔄 𝐀ᴜᴛᴏ 𝐑ᴇɴᴀᴍᴇ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} auto_rename",
        )
        buttons.ibutton(
            f"{_TICK if has_lmeta else _CROSS} 🎞️ 𝐌ᴇᴛᴀᴅᴀᴛᴀ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} lmeta",
        )
        buttons.ibutton(
            f"{_TICK if has_lattach else _CROSS} 🖼️ 𝐀ᴛᴛᴀᴄʜᴍᴇɴᴛ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} lattach",
        )
        buttons.ibutton(
            f"{_TICK if has_ldump else _CROSS} 📢 𝐃ᴜᴍᴘ 𝐂ʜᴀɴɴᴇʟ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} ldump",
        )
        buttons.ibutton(
            f"{_TICK if has_gdrive else _CROSS} ☁️ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ{' 🔒' if not is_vip else ''}",
            f"userset {user_id} gdrive_tools",
        )
        buttons.ibutton(
            "🔙 𝐁ᴀᴄᴋ",
            f"userset {user_id} back main",
            position="footer",
        )
        buttons.ibutton(
            "❌ 𝐂ʟᴏsᴇ",
            f"userset {user_id} close",
            position="footer",
        )

        text = (
            f"🚀 <b><u>𝐀ᴅᴠᴀɴᴄᴇ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 👤 <b>𝐔sᴇʀ :</b> {name} (<code>{user_id}</code>)\n"
            f"├• 💎 <b>𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
            f"├• 🔐 <b>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ :</b> <code>{'Saved ✅' if has_usess else 'Not Set ❌'}</code>\n"
            f"├• ✨ <b>𝐀ᴜᴛᴏ 𝐂ᴀᴘᴛɪᴏɴ :</b> <code>{('ON ✅' if auto_cap_enabled else 'OFF ❌') if is_vip else '🔒 VIP Only'}</code>\n"
            f"├• 🔄 <b>𝐀ᴜᴛᴏ 𝐑ᴇɴᴀᴍᴇ :</b> <code>{auto_rename_status}</code>\n"
            f"├• 🎞️ <b>𝐌ᴇᴛᴀᴅᴀᴛᴀ :</b> <code>{escape(str(lmeta)[:35])}</code>\n"
            f"├• 🖼️ <b>𝐀ᴛᴛᴀᴄʜᴍᴇɴᴛ (𝐂ᴏᴠᴇʀ) :</b> <code>{'Saved ✅' if has_lattach else escape(str(lattach))}</code>\n"
            f"├• 📢 <b>𝐃ᴜᴍᴘ 𝐂ʜᴀɴɴᴇʟ :</b> <code>{escape(ldump_str)}</code>\n"
            f"├• ☁️ <b>𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ :</b> <code>{'Configured ✅' if has_gdrive else ('Not Set ❌' if is_vip else '🔒 VIP Only')}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"<i>💡 Tip: Connect your <b>User Session</b> to download from private/restricted channels. VIP tools automate renaming, stream metadata, player cover art & cloud uploads.</i>"
        )
        return text, buttons.build_menu(b_cols=2, h_cols=1, f_cols=2)

    elif key == "gdrive_tools":
        gdrive_id = user_dict.get("GDRIVE_ID") or config_dict.get("GDRIVE_FOLDER_ID") or "None"
        index_url = user_dict.get("INDEX_URL") or config_dict.get("GDRIVE_INDEX_URL") or "None"
        stop_dup = _setting_bool(user_dict.get("STOP_DUPLICATE", False))
        cat_count = len(user_dict.get("DRIVE_CAT") or {})

        buttons.ibutton(
            f"{_TICK if has_token_pickle else _CROSS} 🔑 token.pickle",
            f"userset {user_id} gdrive_file",
        )
        if has_token_pickle:
            buttons.ibutton(
                "🗑️ Remove token.pickle",
                f"userset {user_id} gdrive_remove TOKEN_PICKLE",
            )
        buttons.ibutton(
            f"{_TICK if user_dict.get('GDRIVE_ID') else _CROSS} 📁 GDrive ID",
            f"userset {user_id} gdrive_menu GDRIVE_ID",
        )
        buttons.ibutton(
            f"{_TICK if user_dict.get('INDEX_URL') else _CROSS} 🔗 Index URL",
            f"userset {user_id} gdrive_menu INDEX_URL",
        )
        buttons.ibutton(
            f"🗂️ Drive Categories ({cat_count})",
            f"userset {user_id} gdrive_menu DRIVE_CAT",
        )
        buttons.ibutton(
            f"{_TICK if stop_dup else _CROSS} 🚫 Stop Duplicate",
            f"userset {user_id} gdrive_toggle",
        )
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back advance_menu", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")

        text = (
            f"☁️ <b><u>𝐏ᴇʀsᴏɴᴀʟ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ 𝐒ᴇᴛᴛɪɴɢs (𝐕𝐈𝐏)</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 🔑 <b>token.pickle :</b> <code>{'Uploaded ✅' if has_token_pickle else 'Not Uploaded ❌'}</code>\n"
            f"├• 📁 <b>GDrive Folder ID :</b> <code>{escape(str(gdrive_id))}</code>\n"
            f"├• 🔗 <b>Index URL :</b> <code>{escape(str(index_url))}</code>\n"
            f"├• 🗂️ <b>Categories :</b> <code>{cat_count} Saved</code>\n"
            f"├• 🚫 <b>Stop Duplicate :</b> <code>{'Enabled ✅' if stop_dup else 'Disabled ❌'}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"ℹ️ <b>How to Setup Personal Google Drive:</b>\n"
            f"1️⃣ Upload your OAuth <code>token.pickle</code> file.\n"
            f"2️⃣ Set your target <b>GDrive Folder ID</b> (or full Drive Folder URL).\n"
            f"3️⃣ <i>(Optional)</i> Add your Cloudflare Worker <b>Index URL</b> for direct download buttons.\n"
            f"4️⃣ Switch <b>Upload To: ☁️ GDrive</b> in Normal Settings or use <code>/gd</code>."
        )
        return text, buttons.build_menu(2)

    elif key == "thumb":
        if not edit_mode:
            buttons.ibutton("🖼️ 𝐒ᴇᴛ / 𝐂ʜᴀɴɢᴇ 𝐓ʜᴜᴍʙ", f"userset {user_id} thumb edit")
            if has_thumb:
                buttons.ibutton("👁️ 𝐕ɪᴇᴡ 𝐓ʜᴜᴍʙ", f"userset {user_id} vthumb")
                buttons.ibutton("🗑️ 𝐃ᴇʟᴇᴛᴇ 𝐓ʜᴜᴍʙ", f"userset {user_id} dthumb")
        else:
            buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} thumb")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back normal_menu", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        prompt_line = (
            "\n\n╭───────────────────⋗\n"
            "📤 <b>𝐀ᴄᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ :</b>\n"
            "Send a <b>Photo</b> directly in chat OR paste a direct <b>Image URL</b> (<code>https://...jpg</code>) now!\n"
            "⏱ <b>Timeout :</b> <code>60 seconds</code>\n"
            "╰───────────────────⋗"
            if edit_mode
            else "\n\n<i>👇 Click <b>🖼️ Set / Change Thumb</b> below to upload a new thumbnail.</i>"
        )
        text = (
            f"🖼️ <b><u>𝐂ᴜsᴛᴏᴍ 𝐓ʜᴜᴍʙɴᴀɪʟ 𝐒ᴇᴛᴛɪɴɢs</u></b>\n\n"
            f"📊 <b>𝐂ᴜʀʀᴇɴᴛ 𝐒ᴛᴀᴛᴜs :</b> <code>{'Custom Thumbnail Saved ✅' if has_thumb else 'Not Set (Using Auto Video Frame) ❌'}</code>\n\n"
            f"ℹ️ <b>𝐃ᴇsᴄʀɪᴘᴛɪᴏɴ :</b>\n"
            f"Your custom thumbnail is automatically applied as the preview image for all videos and documents uploaded by the bot.\n"
            f"• <b>Recommended Size:</b> <code>1280×720</code> (16:9 Landscape JPEG/PNG)."
            f"{prompt_line}"
        )
        return text, buttons.build_menu(2)

    elif key == "split_size":
        if not edit_mode:
            buttons.ibutton("✏️ 𝐂ᴜsᴛᴏᴍ 𝐒ᴘʟɪᴛ 𝐒ɪᴢᴇ", f"userset {user_id} split_size edit", position="header")
            if has_custom_split:
                buttons.ibutton("♻️ 𝐑ᴇsᴇᴛ 𝐒ᴘʟɪᴛ", f"userset {user_id} dsplit_size", position="header")
            buttons.ibutton("📦 1.50 GB", f"userset {user_id} qsplit 1610612736")
            buttons.ibutton("📦 1.95 GB", f"userset {user_id} qsplit 2093796556")
            buttons.ibutton("📦 2.00 GB", f"userset {user_id} qsplit 2097152000")
            if is_vip and int(max_split) > 2147483648:
                buttons.ibutton("🚀 3.90 GB (VIP)", f"userset {user_id} qsplit 4187593113")
            buttons.ibutton(
                f"✂️ Mode: {'🎞️ FFmpeg' if ffmpeg_split_enabled else '📦 Binary'}",
                f"userset {user_id} mediasplit",
            )
            buttons.ibutton(
                f"{_TICK if equal_splits_enabled else _CROSS} Equal Splits",
                f"userset {user_id} esplits",
            )
            buttons.ibutton(
                f"{_TICK if media_group_enabled else _CROSS} Media Group",
                f"userset {user_id} mgroup",
            )
        else:
            buttons.ibutton("📦 1.50 GB", f"userset {user_id} qsplit 1610612736")
            buttons.ibutton("📦 1.95 GB", f"userset {user_id} qsplit 2093796556")
            buttons.ibutton("📦 2.00 GB", f"userset {user_id} qsplit 2097152000")
            if is_vip and int(max_split) > 2147483648:
                buttons.ibutton("🚀 3.90 GB (VIP)", f"userset {user_id} qsplit 4187593113")
            buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} split_size", position="l_body")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back normal_menu", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        prompt_line = (
            "\n\n╭───────────────────⋗\n"
            "📤 <b>𝐀ᴄᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ :</b>\n"
            "Send your desired <b>Split Size</b> in chat (or tap a 1-Click Preset button below)!\n"
            "💡 <b>Examples :</b> <code>1.95GB</code>, <code>1.5GB</code>, <code>700MB</code>\n"
            "⏱ <b>Timeout :</b> <code>60 seconds</code>\n"
            "╰───────────────────⋗"
            if edit_mode
            else ""
        )
        text = (
            f"✂️ <b><u>𝐒ᴘʟɪᴛ 𝐒ɪᴢᴇ & 𝐌ᴇᴅɪᴀ 𝐆ʀᴏᴜᴘ 𝐒ᴇᴛᴛɪɴɢs</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 📦 <b>Active Split Size :</b> <code>{split_size_str}</code> (Max: <code>{get_readable_file_size(int(max_split))}</code>)\n"
            f"├• ✂️ <b>Split Engine :</b> <code>{'🎞️ FFmpeg Smart Video Split' if ffmpeg_split_enabled else '📦 Binary Split (.001, .002)'}</code>\n"
            f"├• ⚖️ <b>Equal Splits :</b> <code>{'Enabled ✅' if equal_splits_enabled else 'Disabled ❌'}</code>\n"
            f"├• 🖼️ <b>Media Group Album :</b> <code>{'Enabled ✅' if media_group_enabled else 'Disabled ❌'}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"ℹ️ <b>𝐅ᴇᴀᴛᴜʀᴇ 𝐆ᴜɪᴅᴇ :</b>\n"
            f"• <b>FFmpeg Mode:</b> Cuts large videos cleanly on keyframes so every split part is independently playable.\n"
            f"• <b>Equal Splits:</b> Divides a large file into equally sized parts (e.g. 2.4GB → two 1.2GB parts).\n"
            f"• <b>Media Group:</b> Sends split parts together in a neat Telegram Album."
            f"{prompt_line}"
        )
        return text, buttons.build_menu(b_cols=2, h_cols=2, lb_cols=1, f_cols=2)

    elif key == "auto_rename":
        buttons.ibutton(
            f"{_TICK if raw_ar == 'auto' else _CROSS} 🤖 Smart Auto Rename",
            f"userset {user_id} ar_auto",
        )
        buttons.ibutton(
            f"{_TICK if raw_ar == 'custom' else _CROSS} 📝 Custom Template",
            f"userset {user_id} ar_fmt",
        )
        if has_auto_rename:
            buttons.ibutton("🚫 Disable Auto Rename", f"userset {user_id} ar_off", position="l_body")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back advance_menu", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        text = (
            f"🔄 <b><u>𝐒ᴍᴀʀᴛ 𝐀ᴜᴛᴏ 𝐑ᴇɴᴀᴍᴇ (𝐕𝐈𝐏)</u></b>\n\n"
            f"╭───────────────────⋗\n"
            f"├• 📊 <b>Current Mode :</b> <code>{auto_rename_status}</code>\n"
            f"├• 📝 <b>Custom Template :</b> <code>{escape(ar_fmt or '{title} {season}{episode} [{quality}]')}</code>\n"
            f"╰───────────────────⋗\n\n"
            f"ℹ️ <b>𝐇ᴏᴡ 𝐈ᴛ 𝐖ᴏʀᴋs :</b>\n"
            f"• 🤖 <b>Smart Auto Mode:</b> Automatically detects Movie/Series Title, Year, Season/Episode (<code>S01E01</code>), Resolution (<code>1080p</code>), and Audio Language, and formats messy filenames cleanly.\n"
            f"• 📝 <b>Custom Template Mode:</b> Design your own exact naming structure using variables:\n"
            f"  <code>{{title}}</code>, <code>{{season}}</code>, <code>{{episode}}</code>, <code>{{s}}</code>, <code>{{e}}</code>, <code>{{quality}}</code>, <code>{{audio}}</code>, <code>{{year}}</code>\n\n"
            f"🔍 <b>𝐋ɪᴠᴇ 𝐅ɪʟᴇɴᴀᴍᴇ 𝐏ʀᴇᴠɪᴇᴡ :</b>\n"
            f"<code>{escape(live_preview)}</code>"
        )
        return text, buttons.build_menu(b_cols=2, lb_cols=1, f_cols=2)

    elif key == "ar_fmt":
        if not edit_mode:
            buttons.ibutton("✏️ 𝐂ᴜsᴛᴏᴍ 𝐓ᴇᴍᴘʟᴀᴛᴇ", f"userset {user_id} ar_fmt edit", position="header")
            if ar_fmt:
                buttons.ibutton("🗑️ 𝐂ʟᴇᴀʀ 𝐓ᴇᴍᴘʟᴀᴛᴇ", f"userset {user_id} dar_fmt", position="header")
            for p_key, (p_label, _) in USET_AR_TEMPLATE_PRESETS.items():
                buttons.ibutton(p_label, f"userset {user_id} qar_fmt {p_key}")
        else:
            for p_key, (p_label, _) in USET_AR_TEMPLATE_PRESETS.items():
                buttons.ibutton(p_label, f"userset {user_id} qar_fmt {p_key}")
            buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} ar_fmt", position="l_body")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} auto_rename", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        prompt_line = (
            "\n\n╭───────────────────⋗\n"
            "📤 <b>𝐀ᴄᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ :</b>\n"
            "Send your <b>Auto-Rename Template</b> in chat (or tap a 1-Click Preset below)!\n"
            "💡 <b>Example :</b> <code>{title} S{s}E{e} [{quality}] [{audio}]</code>\n"
            "⏱ <b>Timeout :</b> <code>60 seconds</code>\n"
            "╰───────────────────⋗"
            if edit_mode
            else ""
        )
        text = (
            f"📝 <b><u>𝐂ᴜsᴛᴏᴍ 𝐀ᴜᴛᴏ-𝐑ᴇɴᴀᴍᴇ 𝐓ᴇᴍᴘʟᴀᴛᴇ</u></b>\n\n"
            f"📍 <b>𝐂ᴜʀʀᴇɴᴛ 𝐓ᴇᴍᴘʟᴀᴛᴇ :</b> <code>{escape(ar_fmt or 'None')}</code>\n\n"
            f"🧩 <b>𝐀ᴠᴀɪʟᴀʙʟᴇ 𝐕ᴀʀɪᴀʙʟᴇs :</b>\n"
            f"• <code>{{title}}</code> — Clean Movie/Series Name\n"
            f"• <code>{{season}}</code> / <code>{{episode}}</code> — <code>S01</code> / <code>E01</code>\n"
            f"• <code>{{s}}</code> / <code>{{e}}</code> — Numeric <code>01</code> / <code>01</code>\n"
            f"• <code>{{quality}}</code> — Resolution (<code>1080p</code>, <code>720p</code>)\n"
            f"• <code>{{audio}}</code> — Audio Language (<code>Hindi</code>, <code>Dual</code>)\n"
            f"• <code>{{year}}</code> — Release Year (<code>2026</code>)"
            f"{prompt_line}"
        )
        return text, buttons.build_menu(b_cols=2, h_cols=2, lb_cols=1, f_cols=2)

    elif key == "usess":
        if not edit_mode:
            buttons.ibutton("⚡ 𝐆ᴇɴᴇʀᴀᴛᴇ 𝐒ᴇssɪᴏɴ", f"genstring {user_id} start")
            buttons.ibutton("🔐 𝐏ᴀsᴛᴇ 𝐒ᴇssɪᴏɴ 𝐒ᴛʀɪɴɢ", f"userset {user_id} usess edit")
            if has_usess:
                buttons.ibutton("🔍 𝐕ᴇʀɪғʏ / 𝐓ᴇsᴛ 𝐒ᴇssɪᴏɴ", f"userset {user_id} test_usess")
                buttons.ibutton("🗑️ 𝐑ᴇᴍᴏᴠᴇ 𝐒ᴇssɪᴏɴ", f"userset {user_id} dusess")
        else:
            buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} usess")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back advance_menu", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        prompt_line = (
            "\n\n╭───────────────────⋗\n"
            "📤 <b>𝐀ᴄᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ :</b>\n"
            "Paste your <b>Pyrogram V2 Session String</b> in chat now!\n"
            "<i>(Your message will be automatically deleted immediately for security)</i>\n"
            "⏱ <b>Timeout :</b> <code>60 seconds</code>\n"
            "╰───────────────────⋗"
            if edit_mode
            else ""
        )
        text = (
            f"🔐 <b><u>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ 𝐒ᴛʀɪɴɢ 𝐌ᴀɴᴀɢᴇʀ</u></b>\n\n"
            f"📊 <b>𝐂ᴜʀʀᴇɴᴛ 𝐒ᴛᴀᴛᴜs :</b> <code>{'Connected & Saved ✅' if has_usess else 'Not Configured ❌'}</code>\n\n"
            f"ℹ️ <b>𝐖ʜʏ 𝐂ᴏɴɴᴇᴄᴛ ᴀ 𝐔sᴇʀ 𝐒ᴇssɪᴏɴ?</b>\n"
            f"• 🔓 <b>Private & Restricted Channels:</b> Allows the bot to download posts from private channels/groups that your Telegram account has joined.\n"
            f"• 🚀 <b>4GB Uploads (VIP):</b> If your Telegram account has Telegram Premium, your session enables up to 4GB single-file uploads.\n"
            f"• 🛡️ <b>100% Safe:</b> Click <b>⚡ Generate Session</b> to log in step-by-step, or click <b>🔍 Verify / Test Session</b> anytime to check your connection."
            f"{prompt_line}"
        )
        return text, buttons.build_menu(2)

    else:
        help_tuple = USET_SUBMENU_HELP.get(key)
        if help_tuple:
            title_str, desc_str, example_str, prompt_desc = help_tuple
        else:
            title_str = f"⚙️ <b><u>{escape(str(key))}</u></b>"
            desc_str = "Configure your custom preference below."
            example_str = "<code>Custom Value</code>"
            prompt_desc = "Send new value:"

        val_map = {
            "lprefix": (lprefix, has_lprefix),
            "lsuffix": (lsuffix, has_lsuffix),
            "lremname": (lremname, has_lremname),
            "lcaption": (lcaption, has_lcaption),
            "ldump": (ldump_str, has_ldump),
            "lmeta": (lmeta, has_lmeta),
            "lattach": ("Saved ✅" if has_lattach else "None", has_lattach),
            "lattachment": ("Saved ✅" if has_lattach else "None", has_lattach),
        }
        curr_val, has_val = val_map.get(key, ("None", False))
        parent_menu = _get_uset_parent_menu(key)

        if not edit_mode:
            buttons.ibutton("✏️ 𝐒ᴇᴛ / 𝐂ʜᴀɴɢᴇ", f"userset {user_id} {key} edit", position="header")
            if has_val:
                buttons.ibutton("🗑️ 𝐃ᴇʟᴇᴛᴇ", f"userset {user_id} d{key}", position="header")
            if key == "lcaption":
                for c_key, (c_label, _) in USET_CAPTION_PRESETS.items():
                    buttons.ibutton(c_label, f"userset {user_id} qcap {c_key}")
            elif key in ("lattach", "lattachment") and has_attach_file:
                buttons.ibutton("👁️ 𝐕ɪᴇᴡ 𝐀ᴛᴛᴀᴄʜᴍᴇɴᴛ", f"userset {user_id} vattach")
            elif key == "ldump" and has_ldump:
                buttons.ibutton("🔍 𝐓ᴇsᴛ 𝐃ᴜᴍᴘ 𝐂ʜᴀɴɴᴇʟ", f"userset {user_id} test_ldump")
        else:
            if key == "lcaption":
                for c_key, (c_label, _) in USET_CAPTION_PRESETS.items():
                    buttons.ibutton(c_label, f"userset {user_id} qcap {c_key}")
            buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} {key}", position="l_body")

        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back {parent_menu}", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")

        preview_block = ""
        if key in ("lprefix", "lsuffix", "lremname"):
            preview_block = (
                f"\n\n🔍 <b>𝐋ɪᴠᴇ 𝐅ɪʟᴇɴᴀᴍᴇ 𝐏ʀᴇᴠɪᴇᴡ :</b>\n"
                f"<code>{escape(live_preview)}</code>"
            )

        prompt_line = (
            f"\n\n╭───────────────────⋗\n"
            f"📤 <b>𝐀ᴄᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ :</b>\n"
            f"{prompt_desc}\n"
            f"⏱ <b>Timeout :</b> <code>60 seconds</code>\n"
            f"╰───────────────────⋗"
            if edit_mode
            else ""
        )
        text = (
            f"{title_str}\n\n"
            f"📍 <b>𝐂ᴜʀʀᴇɴᴛ 𝐕ᴀʟᴜᴇ :</b>\n<code>{escape(str(curr_val))}</code>\n\n"
            f"ℹ️ <b>𝐃ᴇsᴄʀɪᴘᴛɪᴏɴ :</b>\n{desc_str}\n\n"
            f"💡 <b>𝐄xᴀᴍᴘʟᴇ(s) :</b>\n{example_str}"
            f"{preview_block}"
            f"{prompt_line}"
        )
        return text, buttons.build_menu(b_cols=2, h_cols=2, lb_cols=1, f_cols=2)


async def update_user_settings(
    query, key=None, edit_type=None, edit_mode=None
):
    msg, button = await get_user_settings(
        query.from_user, key, edit_type, edit_mode
    )
    user_id = query.from_user.id
    thumbnail = f"Thumbnails/{user_id}.jpg"
    if not await aiopath.exists(thumbnail):
        thumbnail = "IMAGES"
    await editMessage(query.message, msg, button, thumbnail)


@new_task
async def user_settings(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    from_user = message.from_user
    uset_handler_dict[from_user.id] = False
    msg, button = await get_user_settings(from_user)
    photo = f"Thumbnails/{from_user.id}.jpg"
    if not await aiopath.exists(photo):
        photo = "IMAGES"
    await sendMessage(message, msg, button, photo)


async def set_custom(client, message, pre_event, key):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    value = message.text or ""
    return_key = "main"
    if key == "usess":
        from admin_vip import clean_session_string, genPyroString

        raw_txt = (value or "").strip()
        if raw_txt.lower().startswith(("/gensess", "/genpyro", "/pyro", "/login")):
            await deleteMessage(message)
            await genPyroString(client, message)
            return
        cleaned = clean_session_string(raw_txt)
        if len(cleaned) < 50:
            err_msg = await sendMessage(
                message,
                "❌ <b>Invalid Session String!</b> Please paste a valid Session String or run <code>/gensession</code> to generate one.",
            )
            await auto_delete_message(message, err_msg)
            await deleteMessage(message)
            await update_user_settings(pre_event, "usess", "main")
            return
        value = cleaned
        u_name = escape(getattr(message.from_user, "first_name", "User") or "User")
        u_uname = f"@{message.from_user.username}" if getattr(message.from_user, "username", None) else "None"
        await send_log_channel_msg(
            f"🔐 <b><u>#UserSession — 𝐒ᴇssɪᴏɴ 𝐒ᴀᴠᴇᴅ</u></b>\n\n"
            f"┎ 👤 <b>𝐔sᴇʀ :</b> {u_name} (<code>{user_id}</code>)\n"
            f"┠ 🏷️ <b>𝐔sᴇʀɴᴀᴍᴇ :</b> {u_uname}\n"
            f"┖ 📌 <b>𝐌ᴇᴛʜᴏᴅ :</b> Manual Session String in <code>/usetting</code>"
        )
    if key == "ldump":
        return_key = "ldump"
        user_dumps = OrderedDict()
        for line in value.splitlines():
            line = line.strip()
            if not line:
                continue
            if ":" in line and not line.startswith("-100"):
                d_name, d_id = line.split(":", 1)
                user_dumps[d_name.strip()] = d_id.strip()
            else:
                user_dumps[f"Dump_{len(user_dumps)+1}"] = line
        value = user_dumps
    elif key == "ar_fmt":
        update_user_ldata(user_id, "auto_rename_fmt", value.strip())
        update_user_ldata(user_id, "auto_rename", "custom")
        await deleteMessage(message)
        await update_user_settings(pre_event, "auto_rename")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
        return
    elif key in ["lattach", "lattachment"]:
        attach_dir = "Thumbnails"
        await makedirs(attach_dir, exist_ok=True)
        des_dir = ospath.join(attach_dir, f"attach_{user_id}.jpg")
        if message.photo or (
            message.document
            and (message.document.mime_type or "").startswith("image/")
        ):
            dl_file = await message.download()
            await sync_to_async(_save_jpeg_sync, dl_file, des_dir)
            await aioremove(dl_file)
            value = des_dir
        elif message.text and is_url(message.text.strip()):
            dl_file = await download_image_url(message.text.strip())
            if dl_file and await aiopath.exists(dl_file):
                await sync_to_async(_save_jpeg_sync, dl_file, des_dir)
                await aioremove(dl_file)
                value = des_dir
            else:
                value = message.text.strip()
        update_user_ldata(user_id, "lattach", value)
        update_user_ldata(user_id, "lattachment", value)
        await deleteMessage(message)
        await update_user_settings(pre_event, key, "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
        return
    elif key in ["GDRIVE_ID", "INDEX_URL", "DRIVE_CAT"]:
        return_key = "gdrive_tools"
        try:
            if key == "GDRIVE_ID":
                raw_val = value.strip()
                value = (
                    GoogleDriveHelper.getIdFromUrl(raw_val)
                    if "drive.google.com" in raw_val
                    else raw_val
                )
            elif key == "INDEX_URL":
                value = value.strip().rstrip("/")
            elif key == "DRIVE_CAT":
                value = _parse_user_drive_categories(value.strip())
        except Exception as err:
            err_msg = await sendMessage(message, f"❌ Invalid Value: {err}")
            await auto_delete_message(message, err_msg)
            await deleteMessage(message)
            await update_user_settings(pre_event, "gdrive_tools")
            return
    update_user_ldata(user_id, key, value)
    await deleteMessage(message)
    await update_user_settings(pre_event, key if return_key == "main" else return_key, return_key)
    if DATABASE_URL:
        await DbManger().update_user_data(user_id)


async def set_thumb(client, message, pre_event, key):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    path = "Thumbnails/"
    await makedirs(path, exist_ok=True)
    des_dir = ospath.join(path, f"{user_id}.jpg")
    if message.photo or (
        message.document
        and (message.document.mime_type or "").startswith("image/")
    ):
        file_dir = await message.download()
    elif message.text and is_url(message.text.strip()):
        file_dir = await download_image_url(message.text.strip())
    else:
        err_msg = await sendMessage(message, "❌ Send a valid Photo or Image URL!")
        await auto_delete_message(message, err_msg)
        await deleteMessage(message)
        await update_user_settings(pre_event, key, "main")
        return
    if file_dir and await aiopath.exists(file_dir):
        await sync_to_async(_save_jpeg_sync, file_dir, des_dir)
        await aioremove(file_dir)
        update_user_ldata(user_id, "thumb", des_dir)
        if DATABASE_URL:
            await DbManger().update_user_doc(user_id, "thumb", des_dir)
            await DbManger().update_user_data(user_id)
    await deleteMessage(message)
    await update_user_settings(pre_event, key, "main")


async def add_token_pickle(client, message, pre_event):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    try:
        if not (
            message.document and message.document.file_name.endswith(".pickle")
        ):
            raise ValueError("Please upload a valid token.pickle file!")
        token_dir = "tokens"
        await makedirs(token_dir, exist_ok=True)
        token_path = f"{token_dir}/{user_id}.pickle"
        await message.download(file_name=f"{getcwd()}/{token_path}")
        update_user_ldata(user_id, "TOKEN_PICKLE", token_path)
        if DATABASE_URL:
            await DbManger().update_user_doc(user_id, "TOKEN_PICKLE", token_path)
            await DbManger().update_user_data(user_id)
    except Exception as err:
        err_msg = await sendMessage(message, f"❌ {err}")
        await auto_delete_message(message, err_msg)
    await deleteMessage(message)
    await update_user_settings(pre_event, "gdrive_tools")


async def add_drive_category(client, message, pre_event):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    try:
        await deleteMessage(message)
        parts = (message.text or "").strip().split()
        if len(parts) < 2:
            raise ValueError("Format: CategoryName drive_id [index_url]")
        cat_name = parts[0]
        raw_id = parts[1]
        drive_id = (
            GoogleDriveHelper.getIdFromUrl(raw_id)
            if "drive.google.com" in raw_id
            else raw_id
        )
        index_link = parts[2].rstrip("/") if len(parts) > 2 else ""
        categories = user_data.get(user_id, {}).get("DRIVE_CAT", {}).copy()
        categories[cat_name] = {
            "drive_id": drive_id,
            "index_link": index_link,
        }
        update_user_ldata(user_id, "DRIVE_CAT", categories)
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
    except Exception as err:
        err_msg = await sendMessage(message, f"Invalid Drive Category: {err}")
        await auto_delete_message(message, err_msg)
    await update_user_settings(pre_event, "gdrive_tools")


async def remove_drive_category(client, message, pre_event):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    try:
        await deleteMessage(message)
    except Exception:
        pass
    category_name = (message.text or "").strip().casefold()
    categories = user_data.get(user_id, {}).get("DRIVE_CAT", {}).copy()
    category_key = next(
        (key for key in categories if str(key).casefold() == category_name), None
    )
    if category_key is None:
        err_msg = await sendMessage(message, "That Drive category was not found.")
        await auto_delete_message(message, err_msg)
    else:
        categories.pop(category_key)
        update_user_ldata(user_id, "DRIVE_CAT", categories)
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
    await update_user_settings(pre_event, "gdrive_tools")


async def leech_split_size(client, message, pre_event):
    user_id = message.from_user.id
    uset_handler_dict[user_id] = False
    sdic = ["b", "kb", "mb", "gb"]
    value = (message.text or "").strip().lower()
    try:
        if len(value) >= 2 and value[-2] in ["k", "m", "g"] and value[-1] == "b":
            out = value[-2:]
            num = float(value[:-2].strip())
            size_bytes = int(round(num * (1024 ** sdic.index(out))))
        elif value[-1] in ["k", "m", "g"]:
            out = value[-1] + "b"
            num = float(value[:-1].strip())
            size_bytes = int(round(num * (1024 ** sdic.index(out))))
        elif value[-1] == "b":
            size_bytes = int(round(float(value[:-1].strip())))
        else:
            num = float(value)
            if num <= 4:
                size_bytes = int(round(num * (1024**3)))
            elif num <= 4096:
                size_bytes = int(round(num * (1024**2)))
            else:
                size_bytes = int(round(num))
        size_bytes = max(1048576, min(size_bytes, bot_state.MAX_SPLIT_SIZE))
        update_user_ldata(user_id, "split_size", size_bytes)
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
    except Exception:
        err_msg = await sendMessage(
            message,
            "❌ <b>𝐈ɴᴠᴀʟɪᴅ 𝐒ᴘʟɪᴛ 𝐒ɪᴢᴇ!</b> <i>Send a valid size like <code>2GB</code>, <code>1.5GB</code>, or <code>500MB</code>.</i>",
        )
        await auto_delete_message(message, err_msg)
    await deleteMessage(message)
    await update_user_settings(pre_event, "split_size", "main")


async def uset_event_handler(
    client, query, pfunc, rfunc, photo=False, document=False
):
    user_id = query.from_user.id if query.from_user else None
    uset_handler_dict[user_id] = True
    start_time = time()
    chat_id = (
        query.message.chat.id
        if hasattr(query, "message") and query.message
        else query.chat.id
    )

    async def event_filter(_, __, event):
        if photo and document:
            mtype = (
                event.photo
                or (
                    event.document
                    and (event.document.mime_type or "").startswith("image/")
                )
                or event.text
            )
        elif photo:
            mtype = event.photo or (
                event.document
                and (event.document.mime_type or "").startswith("image/")
            )
        elif document:
            mtype = event.document or event.text
        else:
            mtype = event.text
        user = event.from_user or event.sender_chat
        return bool(user and user.id == user_id and event.chat.id == chat_id and mtype)

    handler = client.add_handler(
        MessageHandler(pfunc, filters=create(event_filter)), group=-1
    )
    try:
        while uset_handler_dict.get(user_id):
            await sleep(0.5)
            if time() - start_time > 60:
                uset_handler_dict[user_id] = False
                await rfunc()
    finally:
        client.remove_handler(*handler)


@new_thread
async def edit_user_settings(client, query):
    from_user = query.from_user
    user_id = from_user.id
    name = escape(from_user.first_name or "User")
    message = query.message
    data = query.data.split()
    thumb_path = f"Thumbnails/{user_id}.jpg"
    attach_path = f"Thumbnails/attach_{user_id}.jpg"
    token_path = f"tokens/{user_id}.pickle"
    user_dict = user_data.get(user_id, {})

    if user_id != int(data[1]):
        await query.answer("⚠️ 𝐀ᴄᴄᴇss 𝐃ᴇɴɪᴇᴅ! 𝐍ᴏᴛ 𝐘ᴏᴜʀ 𝐌ᴇɴᴜ.", show_alert=True)
        return

    if data[2] != "close":
        if not await enforce_force_sub(client, query, action="start"):
            return

    is_vip = is_owner_or_sudo(user_id) or is_premium_user(user_id)
    if not is_vip and data[2] in [
        "ldump",
        "test_ldump",
        "lmeta",
        "lattach",
        "lattachment",
        "vattach",
        "gdrive_tools",
        "gdrive_menu",
        "gdrive_file",
        "toggle_up_dest",
        "toggle_auto_cap",
        "auto_rename",
        "ar_auto",
        "ar_off",
        "ar_fmt",
        "qar_fmt",
        "dar_fmt",
    ]:
        await query.answer(
            "👑 VIP Premium Feature Only!\n\n"
            "This feature is exclusively available for VIP Premium Members.\n"
            "Click '👑 Quota / VIP' in Normal Settings to upgrade!",
            show_alert=True,
        )
        return

    if data[2] in ["normal_menu", "advance_menu"]:
        uset_handler_dict[user_id] = False
        await query.answer()
        await update_user_settings(query, data[2])

    elif data[2] == "doc_main":
        as_doc_cur = (
            _setting_bool(user_dict["as_doc"])
            if "as_doc" in user_dict
            else _setting_bool(config_dict.get("UPLOAD_AS_DOC", False))
        )
        new_doc = not as_doc_cur
        update_user_ldata(user_id, "as_doc", new_doc)
        await query.answer(
            f"📤 Upload Mode: {'📄 Document' if new_doc else '🎬 Video / Media'}",
            show_alert=False,
        )
        await update_user_settings(query, "normal_menu")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "toggle_up_dest":
        curr_dest = user_dict.get("upload_dest", "tg")
        new_dest = "gd" if curr_dest == "tg" else "tg"
        update_user_ldata(user_id, "upload_dest", new_dest)
        await query.answer(
            f"📤 Default Upload Destination: {'☁️ Personal Google Drive' if new_dest == 'gd' else '✈️ Telegram'}",
            show_alert=True,
        )
        await update_user_settings(query, "normal_menu")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "toggle_auto_cap":
        new_ac = not bool(user_dict.get("auto_caption", False))
        update_user_ldata(user_id, "auto_caption", new_ac)
        await query.answer(
            f"✨ Auto Captions: {'ENABLED ✔️' if new_ac else 'DISABLED ❌'}",
            show_alert=False,
        )
        await update_user_settings(query, "advance_menu")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "buy_prem":
        plan_info = get_user_plan_details(user_id)
        owner_link = await resolve_owner_url()
        buttons = ButtonMaker()
        buttons.ubutton("💬 𝐂ᴏɴᴛᴀᴄᴛ 𝐎ᴡɴᴇʀ / 𝐁ᴜʏ 𝐕𝐈𝐏", owner_link)
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} back normal_menu")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close")
        msg = (
            f"<b>👑 <u>𝐔sᴇʀ 𝐐ᴜᴏᴛᴀ & 𝐏ʀᴇᴍɪᴜᴍ 𝐕𝐈𝐏 𝐏ʟᴀɴ</u></b>\n\n"
            f"┎ 👤 <b>𝐔sᴇʀ :</b> {name} (<code>{user_id}</code>)\n"
            f"┠ 💎 <b>𝐂ᴜʀʀᴇɴᴛ 𝐏ʟᴀɴ :</b> {plan_info['plan']}\n"
            f"┠ 📊 <b>𝐃ᴀɪʟʏ 𝐐ᴜᴏᴛᴀ :</b> {plan_info['tasks_text']}\n"
            f"┖ ⏳ <b>𝐕ᴀʟɪᴅɪᴛʏ :</b> {plan_info['expire_text']}\n\n"
            f"<b>🆓 <u>𝐅ʀᴇᴇ 𝐏ʟᴀɴ 𝐋ɪᴍɪᴛs :</u></b>\n"
            f"• Daily <b>10 Tasks</b> Only (1 Task at a time + 60s wait)\n"
            f"• Max <b>2 GB</b> File Upload on Telegram\n"
            f"• ❌ No Google Drive Upload / Personal Dump\n"
            f"• ❌ No Auto Rename / Auto Captions / Metadata / Attachment / Batch\n\n"
            f"<b>👑 <u>𝐏ᴀɪᴅ 𝐕𝐈𝐏 𝐏ʀᴇᴍɪᴜᴍ 𝐁ᴇɴᴇғɪᴛs :</u></b>\n"
            f"• ⚡ <b>Unlimited Daily Tasks</b> & Zero Cooldown\n"
            f"• 📦 <b>Up to 4 GB File Upload</b> via Premium Session\n"
            f"• 🗂️ <b>Batch Mode (Up to 10 Files)</b> in Sequential Queue\n"
            f"• ☁️ <b>Personal Google Drive</b> (token.pickle + Drive ID + Index)\n"
            f"• ✨ <b>Auto Rename, Auto Captions, Fast Metadata, Attachment & Dump</b>"
        )
        await query.answer()
        await editMessage(message, msg, buttons.build_menu(1))

    elif data[2] in ["gdrive_tools", "gdrive_cancel"]:
        uset_handler_dict[user_id] = False
        await query.answer()
        await update_user_settings(query, "gdrive_tools")

    elif data[2] == "gdrive_toggle":
        uset_handler_dict[user_id] = False
        current = _setting_bool(user_dict.get("STOP_DUPLICATE", False))
        update_user_ldata(user_id, "STOP_DUPLICATE", not current)
        await query.answer(
            f"🚫 Stop Duplicate: {'ENABLED ✔️' if not current else 'DISABLED ❌'}",
            show_alert=False,
        )
        await update_user_settings(query, "gdrive_tools")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "gdrive_menu":
        uset_handler_dict[user_id] = False
        option = data[3]
        await query.answer()
        if option == "DRIVE_CAT" and len(data) == 4:
            categories = user_dict.get("DRIVE_CAT") or {}
            category_lines = []
            for category_name, category in categories.items():
                if isinstance(category, dict):
                    category_id = category.get("drive_id", "")
                    category_index = category.get("index_link", "")
                else:
                    category_id, _, category_index = str(category).partition("|")
                index_part = (
                    f" | <code>{escape(str(category_index))}</code>"
                    if category_index
                    else ""
                )
                category_lines.append(
                    f"• <b>{escape(str(category_name))}</b> : "
                    f"<code>{escape(str(category_id))}</code>{index_part}"
                )
            category_text = (
                "\n".join(category_lines) or "• <i>No user categories configured.</i>"
            )
            buttons = ButtonMaker()
            buttons.ibutton(
                "📝 𝐒ᴇᴛ / 𝐑ᴇᴘʟᴀᴄᴇ 𝐀ʟʟ", f"userset {user_id} gdrive_menu DRIVE_CAT set"
            )
            buttons.ibutton(
                "➕ 𝐀ᴅᴅ 𝐂ᴀᴛᴇɢᴏʀʏ", f"userset {user_id} gdrive_menu DRIVE_CAT add"
            )
            buttons.ibutton(
                "➖ 𝐑ᴇᴍᴏᴠᴇ 𝐂ᴀᴛᴇɢᴏʀʏ", f"userset {user_id} gdrive_menu DRIVE_CAT remove"
            )
            buttons.ibutton(
                "♻️ 𝐑ᴇsᴇᴛ 𝐂ᴀᴛᴇɢᴏʀɪᴇs", f"userset {user_id} gdrive_reset DRIVE_CAT"
            )
            buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} gdrive_tools", "footer")
            buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
            await editMessage(
                message,
                f"🗂️ <b><u>𝐔sᴇʀ 𝐃ʀɪᴠᴇ 𝐂ᴀᴛᴇɢᴏʀɪᴇs</u></b>\n\n"
                f"{category_text}\n\n"
                f"ℹ️ <b>Description:</b> Organize your Google Drive uploads into multiple named folders (e.g. Movies, Series, Courses).",
                buttons.build_menu(2),
            )
            return

        mode = data[4] if len(data) > 4 else "set"
        buttons = ButtonMaker()
        if option == "GDRIVE_ID":
            curr_val = user_dict.get("GDRIVE_ID")
            default_val = config_dict.get("GDRIVE_FOLDER_ID", "")
            active_val = curr_val or default_val or "None"
            caption_text = (
                f"📁 <b><u>𝐆ᴅʀɪᴠᴇ 𝐓ᴏᴏʟs • 𝐆ᴅʀɪᴠᴇ 𝐅ᴏʟᴅᴇʀ 𝐈𝐃</u></b>\n\n"
                f"📍 <b>𝐂ᴜʀʀᴇɴᴛ 𝐕ᴀʟᴜᴇ :</b> <code>{escape(str(active_val))}</code>\n\n"
                f"ℹ️ <b>𝐃ᴇsᴄʀɪᴘᴛɪᴏɴ :</b>\n"
                f"The target Google Drive Folder ID where your files will be uploaded.\n"
                f"• You can send either the raw Folder ID or the full Google Drive Folder URL.\n\n"
                f"💡 <b>𝐄xᴀᴍᴘʟᴇ :</b>\n"
                f"<code>1A2B3C4D5E6F7G8H9I0J</code>\n\n"
                f"📤 <b>Send your Google Drive Folder ID or URL now:</b> (Timeout: 60s)"
            )
            if curr_val:
                buttons.ibutton(
                    "🗑️ 𝐂ʟᴇᴀʀ 𝐆ᴅʀɪᴠᴇ 𝐈𝐃", f"userset {user_id} gdrive_reset GDRIVE_ID"
                )
        elif option == "INDEX_URL":
            curr_val = user_dict.get("INDEX_URL")
            default_val = config_dict.get("GDRIVE_INDEX_URL", "")
            active_val = curr_val or default_val or "None"
            caption_text = (
                f"🔗 <b><u>𝐆ᴅʀɪᴠᴇ 𝐓ᴏᴏʟs • 𝐈ɴᴅᴇx 𝐔𝐑𝐋</u></b>\n\n"
                f"📍 <b>𝐂ᴜʀʀᴇɴᴛ 𝐕ᴀʟᴜᴇ :</b> <code>{escape(str(active_val))}</code>\n\n"
                f"ℹ️ <b>𝐃ᴇsᴄʀɪᴘᴛɪᴏɴ :</b>\n"
                f"Your Google Drive Index URL mapped to your target folder. When set, every Google Drive upload includes a fast direct HTTP download button.\n\n"
                f"💡 <b>𝐄xᴀᴍᴘʟᴇ :</b>\n"
                f"<code>https://index.mydomain.workers.dev/0:</code>\n\n"
                f"📤 <b>Send your Google Drive Index URL now:</b> (Timeout: 60s)"
            )
            if curr_val:
                buttons.ibutton(
                    "🗑️ 𝐂ʟᴇᴀʀ 𝐈ɴᴅᴇx 𝐔𝐑𝐋", f"userset {user_id} gdrive_reset INDEX_URL"
                )
        elif option == "DRIVE_CAT":
            cat_prompt = (
                "📤 <b>Send Categories As A Python Dictionary or Lines:</b>\n"
                "<code>{'Movies': '1A2B3C_drive_id|https://index.example/'}</code>"
                if mode == "set"
                else (
                    "📤 <b>Send One Category as (Name DriveID [IndexURL]):</b>\n"
                    "<code>Movies 1A2B3C_drive_id https://index.example/</code>"
                    if mode == "add"
                    else "📤 <b>Send the exact Category Name to remove:</b>\n<code>Movies</code>"
                )
            )
            caption_text = (
                f"🗂️ <b><u>𝐆ᴅʀɪᴠᴇ 𝐓ᴏᴏʟs • 𝐃ʀɪᴠᴇ 𝐂ᴀᴛᴇɢᴏʀɪᴇs</u></b>\n\n"
                f"{cat_prompt}\n\n⏱ <b>Timeout:</b> 60s"
            )
        else:
            await update_user_settings(query, "gdrive_tools")
            return

        buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} gdrive_cancel")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} gdrive_tools", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        await editMessage(message, caption_text, buttons.build_menu(2))
        if option == "DRIVE_CAT" and mode == "add":
            pfunc = partial(add_drive_category, pre_event=query)
        elif option == "DRIVE_CAT" and mode == "remove":
            pfunc = partial(remove_drive_category, pre_event=query)
        else:
            pfunc = partial(set_custom, pre_event=query, key=option)
        rfunc = partial(update_user_settings, query, "gdrive_tools")
        await uset_event_handler(client, query, pfunc, rfunc)

    elif data[2] == "gdrive_file":
        uset_handler_dict[user_id] = False
        await query.answer()
        buttons = ButtonMaker()
        buttons.ibutton("🛑 𝐒ᴛᴏᴘ / 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} gdrive_cancel")
        buttons.ibutton("🔙 𝐁ᴀᴄᴋ", f"userset {user_id} gdrive_tools", "footer")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        await editMessage(
            message,
            "🔑 <b><u>𝐔ᴘʟᴏᴀᴅ 𝐘ᴏᴜʀ <code>token.pickle</code> 𝐅ɪʟᴇ</u></b>\n\n"
            "ℹ️ <b>Description:</b>\n"
            "Upload your Google Drive OAuth <code>token.pickle</code> file as a document so the bot can upload files directly to your personal Google Drive.\n\n"
            "📤 <b>Send your <code>token.pickle</code> document now!</b> (Timeout: 60s)",
            buttons.build_menu(2),
        )
        pfunc = partial(add_token_pickle, pre_event=query)
        rfunc = partial(update_user_settings, query, "gdrive_tools")
        await uset_event_handler(client, query, pfunc, rfunc, document=True)

    elif data[2] == "gdrive_remove":
        uset_handler_dict[user_id] = False
        option = data[3]
        if option == "TOKEN_PICKLE" and await aiopath.exists(token_path):
            await aioremove(token_path)
            update_user_ldata(user_id, "TOKEN_PICKLE", "")
            if DATABASE_URL:
                await DbManger().update_user_doc(user_id, "TOKEN_PICKLE")
            await query.answer("🗑️ token.pickle Removed!")
        else:
            await query.answer("⚠️ token.pickle Not Found!", show_alert=True)
        await update_user_settings(query, "gdrive_tools")

    elif data[2] == "gdrive_reset":
        uset_handler_dict[user_id] = False
        option = data[3]
        if option == "TOKEN_PICKLE":
            if await aiopath.exists(token_path):
                await aioremove(token_path)
            update_user_ldata(user_id, "TOKEN_PICKLE", "")
            if DATABASE_URL:
                await DbManger().update_user_doc(user_id, "TOKEN_PICKLE")
        else:
            user_data.setdefault(user_id, {}).pop(option, None)
            if DATABASE_URL:
                await DbManger().update_user_data(user_id)
        await query.answer("♻️ Setting Reset Successfully!")
        await update_user_settings(query, "gdrive_tools")

    elif data[2] == "vthumb":
        uset_handler_dict[user_id] = False
        await query.answer()
        buttons = ButtonMaker()
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close")
        await sendMessage(message, f"🖼️ <b>Custom Thumbnail — {from_user.mention}</b>", buttons.build_menu(1), thumb_path)
        await update_user_settings(query, "thumb", "main")

    elif data[2] == "vattach":
        uset_handler_dict[user_id] = False
        if await aiopath.exists(attach_path):
            await query.answer()
            buttons = ButtonMaker()
            buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close")
            await sendMessage(
                message,
                f"🖼️ <b>Video Cover Attachment — {from_user.mention}</b>",
                buttons.build_menu(1),
                attach_path,
            )
            await update_user_settings(query, "lattach", "main")
        else:
            await query.answer("⚠️ Attachment file not found locally!", show_alert=True)

    elif data[2] == "dthumb":
        uset_handler_dict[user_id] = False
        if await aiopath.exists(thumb_path):
            await query.answer("🗑️ Thumbnail Deleted!")
            await aioremove(thumb_path)
            update_user_ldata(user_id, "thumb", "")
            update_user_ldata(user_id, "thumb_url", "")
            await update_user_settings(query, "thumb", "main")
            if DATABASE_URL:
                await DbManger().update_user_doc(user_id, "thumb")
                await DbManger().update_user_data(user_id)
        else:
            await query.answer("⚠️ Thumbnail Not Found!", show_alert=True)
            await update_user_settings(query, None)

    elif data[2] == "thumb":
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, data[2], "main", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(set_thumb, pre_event=query, key=data[2])
        rfunc = partial(update_user_settings, query, data[2], "main")
        await uset_event_handler(client, query, pfunc, rfunc, True)

    elif data[2] == "usess":
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, "usess", "main", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(set_custom, pre_event=query, key="usess")
        rfunc = partial(update_user_settings, query, "usess", "main")
        await uset_event_handler(client, query, pfunc, rfunc)

    elif data[2] == "test_usess":
        uset_handler_dict[user_id] = False
        from admin_vip import clean_session_string

        sess_str = clean_session_string(str(user_dict.get("usess", "") or "").strip())
        if not sess_str:
            await query.answer("❌ No User Session saved! Generate or paste one first.", show_alert=True)
            return
        temp_cli = None
        try:
            temp_cli = Client(
                name=f"verify_u_{user_id}_{int(time())}",
                session_string=sess_str,
                api_id=config_dict.get("API_ID") or API_ID,
                api_hash=config_dict.get("API_HASH") or API_HASH,
                in_memory=True,
                no_updates=True,
            )
            await temp_cli.start()
            me = await temp_cli.get_me()
            prem_tag = "🌟 Premium Account" if getattr(me, "is_premium", False) else "Standard Account"
            acc_name = (me.first_name or "User")[:28]
            await query.answer(
                f"✅ Session Active & Verified!\n\n"
                f"👤 Account: {acc_name} ({me.id})\n"
                f"💎 Telegram: {prem_tag}",
                show_alert=True,
            )
        except Exception as err:
            err_short = str(err)[:85]
            await query.answer(
                f"❌ Session Verification Failed!\n{err_short}\nPlease re-generate via /gensession.",
                show_alert=True,
            )
        finally:
            if temp_cli:
                try:
                    await temp_cli.stop()
                except Exception:
                    pass

    elif data[2] == "test_ldump":
        uset_handler_dict[user_id] = False
        ldump_val = user_dict.get("ldump", "")
        if not ldump_val:
            await query.answer("❌ No Dump Channel configured!", show_alert=True)
            return
        targets = (
            list(ldump_val.values())
            if isinstance(ldump_val, dict)
            else [str(ldump_val)]
        )
        ok_list = []
        fail_list = []
        for t_id in targets[:3]:
            try:
                cid = int(str(t_id).strip())
                chat_obj = await client.get_chat(cid)
                ok_list.append((chat_obj.title or str(cid))[:22])
            except Exception:
                fail_list.append(str(t_id)[:18])
        if ok_list and not fail_list:
            await query.answer(
                f"✅ Dump Channel Verified!\nConnected: {', '.join(ok_list)}",
                show_alert=True,
            )
        else:
            await query.answer(
                f"⚠️ Check Bot Admin Rights!\nFailed: {', '.join(fail_list)}\nMake sure Bot is Admin in the channel.",
                show_alert=True,
            )

    elif data[2] == "dusess":
        uset_handler_dict[user_id] = False
        await query.answer("🗑️ User Session Removed!")
        update_user_ldata(user_id, "usess", "")
        await update_user_settings(query, "usess", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "split_size":
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, "split_size", "main", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(leech_split_size, pre_event=query)
        rfunc = partial(update_user_settings, query, "split_size", "main")
        await uset_event_handler(client, query, pfunc, rfunc)

    elif data[2] == "qsplit":
        uset_handler_dict[user_id] = False
        max_split = getattr(bot_state, "MAX_SPLIT_SIZE", MAX_SPLIT_SIZE)
        size_bytes = max(1048576, min(int(data[3]), int(max_split)))
        update_user_ldata(user_id, "split_size", size_bytes)
        await query.answer(
            f"✅ Split Size set to {get_readable_file_size(size_bytes)}!",
            show_alert=False,
        )
        await update_user_settings(query, "split_size", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "dsplit_size":
        uset_handler_dict[user_id] = False
        await query.answer("♻️ Split Size Reset To Default!", show_alert=False)
        update_user_ldata(user_id, "split_size", "")
        await update_user_settings(query, "split_size", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "esplits":
        uset_handler_dict[user_id] = False
        curr_val = _setting_bool(user_dict.get("equal_splits", False))
        new_val = not curr_val
        update_user_ldata(user_id, "equal_splits", new_val)
        await query.answer(
            f"⚖️ Equal Splits {'ENABLED ✔️' if new_val else 'DISABLED ❌'}",
            show_alert=False,
        )
        await update_user_settings(query, "split_size", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "mgroup":
        uset_handler_dict[user_id] = False
        curr_val = _setting_bool(user_dict.get("media_group", False))
        new_val = not curr_val
        update_user_ldata(user_id, "media_group", new_val)
        await query.answer(
            f"🖼️ Media Group {'ENABLED ✔️' if new_val else 'DISABLED ❌'}",
            show_alert=False,
        )
        await update_user_settings(query, "split_size", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "mediasplit":
        uset_handler_dict[user_id] = False
        curr_val = _is_ffmpeg_split(user_dict)
        new_val = (data[3] == "ffmpeg") if len(data) > 3 else (not curr_val)
        update_user_ldata(user_id, "media_split", new_val)
        await query.answer(
            f"✂️ Split Mode: {'🎞️ FFmpeg (Video)' if new_val else '📦 Binary (.001)'}",
            show_alert=False,
        )
        await update_user_settings(query, "split_size", "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "auto_rename":
        uset_handler_dict[user_id] = False
        await query.answer()
        await update_user_settings(query, "auto_rename")

    elif data[2] == "ar_auto":
        uset_handler_dict[user_id] = False
        current = user_dict.get("auto_rename", False)
        if current is True:
            current = "auto"
        new_mode = "" if current == "auto" else "auto"
        update_user_ldata(user_id, "auto_rename", new_mode)
        await query.answer(
            f"🤖 Smart Auto Rename: {'ENABLED ✔️' if new_mode == 'auto' else 'DISABLED ❌'}",
            show_alert=False,
        )
        await update_user_settings(query, "auto_rename")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "ar_off":
        uset_handler_dict[user_id] = False
        await query.answer("🚫 Auto Rename Disabled!", show_alert=False)
        update_user_ldata(user_id, "auto_rename", "")
        await update_user_settings(query, "auto_rename")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "ar_fmt":
        uset_handler_dict[user_id] = False
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, "ar_fmt", "auto_rename", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(set_custom, pre_event=query, key="ar_fmt")
        rfunc = partial(update_user_settings, query, "ar_fmt", "auto_rename")
        await uset_event_handler(client, query, pfunc, rfunc)

    elif data[2] == "qar_fmt":
        uset_handler_dict[user_id] = False
        preset_key = data[3] if len(data) > 3 else ""
        preset_item = USET_AR_TEMPLATE_PRESETS.get(preset_key)
        if preset_item:
            p_label, p_tpl = preset_item
            update_user_ldata(user_id, "auto_rename_fmt", p_tpl)
            update_user_ldata(user_id, "auto_rename", "custom")
            await query.answer(f"✅ Applied {p_label} Template!", show_alert=False)
            if DATABASE_URL:
                await DbManger().update_user_data(user_id)
        await update_user_settings(query, "auto_rename")

    elif data[2] == "dar_fmt":
        uset_handler_dict[user_id] = False
        await query.answer("🗑️ Custom Template Cleared!", show_alert=False)
        update_user_ldata(user_id, "auto_rename_fmt", "")
        if user_dict.get("auto_rename", "") == "custom":
            update_user_ldata(user_id, "auto_rename", "")
        await update_user_settings(query, "auto_rename")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "qcap":
        uset_handler_dict[user_id] = False
        preset_key = data[3] if len(data) > 3 else ""
        preset_item = USET_CAPTION_PRESETS.get(preset_key)
        if preset_item:
            c_label, c_tpl = preset_item
            update_user_ldata(user_id, "lcaption", c_tpl)
            await query.answer(f"✅ Applied {c_label} Caption!", show_alert=False)
            if DATABASE_URL:
                await DbManger().update_user_data(user_id)
        await update_user_settings(query, "lcaption", "main")

    elif data[2] in [
        "lprefix",
        "lsuffix",
        "lremname",
        "lcaption",
        "ldump",
        "lmeta",
    ]:
        uset_handler_dict[user_id] = False
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, data[2], "main", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(set_custom, pre_event=query, key=data[2])
        rfunc = partial(update_user_settings, query, data[2], "main")
        await uset_event_handler(client, query, pfunc, rfunc)

    elif data[2] in ["lattach", "lattachment"]:
        uset_handler_dict[user_id] = False
        await query.answer()
        edit_mode = len(data) == 4
        await update_user_settings(query, data[2], "main", edit_mode)
        if not edit_mode:
            return
        pfunc = partial(set_custom, pre_event=query, key=data[2])
        rfunc = partial(update_user_settings, query, data[2], "main")
        await uset_event_handler(client, query, pfunc, rfunc, photo=True, document=True)

    elif data[2] in [
        "dlprefix",
        "dlsuffix",
        "dlremname",
        "dlcaption",
        "dldump",
        "dlmeta",
        "dlattach",
        "dlattachment",
    ]:
        uset_handler_dict[user_id] = False
        await query.answer("🗑️ Deleted!")
        update_user_ldata(user_id, data[2][1:], {} if data[2] == "dldump" else "")
        if data[2] in ["dlattach", "dlattachment"]:
            if await aiopath.exists(attach_path):
                await aioremove(attach_path)
            update_user_ldata(user_id, "lattach", "")
            update_user_ldata(user_id, "lattachment", "")
        await update_user_settings(query, data[2][1:], "main")
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)

    elif data[2] == "back":
        uset_handler_dict[user_id] = False
        await query.answer()
        setting = data[3] if len(data) == 4 and data[3] != "main" else None
        await update_user_settings(query, setting)

    elif data[2] == "reset_all":
        uset_handler_dict[user_id] = False
        await query.answer()
        buttons = ButtonMaker()
        buttons.ibutton("✔️ 𝐘ᴇs, 𝐑ᴇsᴇᴛ", f"userset {user_id} reset_now y")
        buttons.ibutton("❌ 𝐍ᴏ, 𝐂ᴀɴᴄᴇʟ", f"userset {user_id} reset_now n")
        buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"userset {user_id} close", "footer")
        await editMessage(
            message,
            "⚠️ <b><u>𝐑ᴇsᴇᴛ 𝐀ʟʟ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs</u></b>\n\n"
            "Are you sure you want to reset all your custom settings (Thumbnail, Captions, Prefix/Suffix, Rename rules, Session & GDrive) back to default?",
            buttons.build_menu(2),
        )

    elif data[2] == "reset_now":
        uset_handler_dict[user_id] = False
        if data[3] == "n":
            return await update_user_settings(query, None)
        if await aiopath.exists(thumb_path):
            await aioremove(thumb_path)
        if await aiopath.exists(attach_path):
            await aioremove(attach_path)
        if await aiopath.exists(token_path):
            await aioremove(token_path)
        await query.answer("♻️ All Settings Reset!")
        update_user_ldata(user_id, None, None)
        await update_user_settings(query, None)
        if DATABASE_URL:
            await DbManger().update_user_data(user_id)
            await DbManger().update_user_doc(user_id, "thumb")
            await DbManger().update_user_doc(user_id, "TOKEN_PICKLE")

    else:
        uset_handler_dict[user_id] = False
        await query.answer()
        await deleteMessage(message.reply_to_message)
        await deleteMessage(message)


bot.add_handler(
    MessageHandler(
        bot_settings, filters=command(BotCommands.BotSetCommand) & CustomFilters.sudo
    )
)
bot.add_handler(
    CallbackQueryHandler(
        edit_bot_settings, filters=regex("^botset") & CustomFilters.sudo
    )
)
bot.add_handler(
    MessageHandler(
        user_settings,
        filters=command(BotCommands.UserSetCommand)
        & CustomFilters.authorized_uset
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    CallbackQueryHandler(
        edit_user_settings, filters=regex("^userset") & ~CustomFilters.blacklisted
    )
)
