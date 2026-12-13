#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import (
    create_subprocess_exec,
    create_subprocess_shell,
    create_task,
    run_coroutine_threadsafe,
    sleep,
)
from asyncio.subprocess import PIPE
from concurrent.futures import ThreadPoolExecutor
from functools import partial, wraps
from html import escape
from os import path as ospath
from random import choice
from re import match as re_match, search as re_search, split as re_split, sub as re_sub
from time import time
from traceback import format_exc

from aiofiles import open as aiopen
from aiofiles.os import mkdir, path as aiopath
from aiohttp import ClientSession
from psutil import boot_time, cpu_percent, disk_usage, net_io_counters, virtual_memory
from pyrogram import Client
from pyrogram.enums import ChatMemberStatus, ChatType
from pyrogram.errors import (
    ChannelInvalid,
    FloodWait,
    MessageEmpty,
    MessageNotModified,
    PeerIdInvalid,
    ReplyMarkupInvalid,
    RPCError,
    UserNotParticipant,
)
from pyrogram.filters import create
from pyrogram.handlers import CallbackQueryHandler
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup, InputMediaPhoto

import config as bot_state
from config import (
    LOG_CHANNEL,
    DOWNLOAD_DIR,
    LOGGER,
    OWNER_ID,
    API_ID,
    API_HASH,
    Interval,
    bot,
    bot_cache,
    botStartTime,
    categories_dict,
    config_dict,
    download_dict,
    download_dict_lock,
    status_reply_dict,
    status_reply_dict_lock,
    user_data,
)

THREADPOOL = ThreadPoolExecutor(max_workers=1000)

SIZE_UNITS = ["B", "KB", "MB", "GB", "TB", "PB", "EB"]

URL_REGEX = r"(?:(?:https?|ftp):\/\/)?[\w/\-?=%.]+\.[\w/\-?=%.]+"
TG_LINK_STRICT_REGEX = r"https?:\/\/(?:t\.me|telegram\.me|telegram\.dog)\/(?:c\/(\d+)\/(?:(\d+)\/)?(\d+)|([a-zA-Z0-9_]+)\/(?:(\d+)\/)?(\d+))"


# ============================================================================
# 1. BOT COMMANDS
# ============================================================================


class _BotCommands:
    def __init__(self):
        self.StartCommand = "start"
        self.SaveCommand = ["dl", "save"]
        self.MirrorCommand = ["gdrive", "gd"]
        self.CancelMirror = "cancel"
        self.CancelAllCommand = ["cancelall"]
        self.StatusCommand = ["status"]
        self.BlacklistCommand = ["blacklist", "ban"]
        self.UnBlacklistCommand = ["unblacklist", "unban"]
        self.BlacklistedCommand = ["blacklisted"]
        self.AddSudoCommand = ["addsudo"]
        self.RmSudoCommand = ["rmsudo"]
        self.PingCommand = ["ping"]
        self.RestartCommand = ["restart"]
        self.StatsCommand = ["stats"]
        self.HelpCommand = ["help"]
        self.LogCommand = ["log"]
        self.BotSetCommand = ["bsetting"]
        self.UserSetCommand = ["usetting"]
        self.BroadcaseCommand = ["broadcast"]
        self.GenPyroCommand = ["gensession", "login"]
        self.AddVipCommand = ["vip"]
        self.RmVipCommand = ["rmvip"]
        self.VipListCommand = ["vips"]
        self.MyPlanCommand = ["myplan"]
        self.ResetQuotaCommand = ["resetquota"]


BotCommands = _BotCommands()


# ============================================================================
# 2. INLINE KEYBOARD BUILDER & HTML HELPERS
# ============================================================================


def strip_html_custom_emojis(text):
    if not text or not isinstance(text, str):
        return text
    return re_sub(r'<emoji\s+id=["\']?\d+["\']?>(.*?)</emoji>', r"\1", text)


def visible_html_len(text):
    if not text or not isinstance(text, str):
        return 0
    return len(re_sub(r"<[^>]+>", "", text))


class ButtonMaker:
    def __init__(self):
        self.__button = []
        self.__header_button = []
        self.__first_body_button = []
        self.__last_body_button = []
        self.__footer_button = []

    def ubutton(self, key, link, position=None):
        clean_key = strip_html_custom_emojis(str(key))
        if not position:
            self.__button.append(InlineKeyboardButton(text=clean_key, url=link))
        elif position == "header":
            self.__header_button.append(InlineKeyboardButton(text=clean_key, url=link))
        elif position == "f_body":
            self.__first_body_button.append(
                InlineKeyboardButton(text=clean_key, url=link)
            )
        elif position == "l_body":
            self.__last_body_button.append(
                InlineKeyboardButton(text=clean_key, url=link)
            )
        elif position == "footer":
            self.__footer_button.append(InlineKeyboardButton(text=clean_key, url=link))

    def ibutton(self, key, data, position=None):
        clean_key = strip_html_custom_emojis(str(key))
        if not position:
            self.__button.append(
                InlineKeyboardButton(text=clean_key, callback_data=data)
            )
        elif position == "header":
            self.__header_button.append(
                InlineKeyboardButton(text=clean_key, callback_data=data)
            )
        elif position == "f_body":
            self.__first_body_button.append(
                InlineKeyboardButton(text=clean_key, callback_data=data)
            )
        elif position == "l_body":
            self.__last_body_button.append(
                InlineKeyboardButton(text=clean_key, callback_data=data)
            )
        elif position == "footer":
            self.__footer_button.append(
                InlineKeyboardButton(text=clean_key, callback_data=data)
            )

    def build_menu(self, b_cols=1, h_cols=8, fb_cols=2, lb_cols=2, f_cols=8):
        menu = [
            self.__button[i : i + b_cols] for i in range(0, len(self.__button), b_cols)
        ]
        if self.__header_button:
            if len(self.__header_button) > h_cols:
                header_buttons = [
                    self.__header_button[i : i + h_cols]
                    for i in range(0, len(self.__header_button), h_cols)
                ]
                menu = header_buttons + menu
            else:
                menu.insert(0, self.__header_button)
        if self.__first_body_button:
            if len(self.__first_body_button) > fb_cols:
                [
                    menu.append(self.__first_body_button[i : i + fb_cols])
                    for i in range(0, len(self.__first_body_button), fb_cols)
                ]
            else:
                menu.append(self.__first_body_button)
        if self.__last_body_button:
            if len(self.__last_body_button) > lb_cols:
                [
                    menu.append(self.__last_body_button[i : i + lb_cols])
                    for i in range(0, len(self.__last_body_button), lb_cols)
                ]
            else:
                menu.append(self.__last_body_button)
        if self.__footer_button:
            if len(self.__footer_button) > f_cols:
                [
                    menu.append(self.__footer_button[i : i + f_cols])
                    for i in range(0, len(self.__footer_button), f_cols)
                ]
            else:
                menu.append(self.__footer_button)
        return InlineKeyboardMarkup(menu)


# ============================================================================
# 3. CUSTOM ACCESS FILTERS
# ============================================================================


class CustomFilters:
    async def owner_filter(self, _, message):
        user_obj = message.from_user or message.sender_chat
        if not user_obj:
            return False
        uid = user_obj.id
        return uid == OWNER_ID

    owner = create(owner_filter)

    async def authorized_user(self, _, message):
        user_obj = message.from_user or message.sender_chat
        if not user_obj:
            return False
        uid = user_obj.id
        chat_id = message.chat.id
        return bool(
            uid == OWNER_ID
            or (
                uid in user_data
                and (
                    user_data[uid].get("is_auth", False)
                    or user_data[uid].get("is_sudo", False)
                    or user_data[uid].get("is_premium", False)
                )
            )
            or (chat_id in user_data and user_data[chat_id].get("is_auth", False))
            or config_dict.get("SEND_TO_PM", True)
            or message.chat.type == ChatType.PRIVATE
        )

    authorized = create(authorized_user)

    async def authorized_uset_filter(self, _, message):
        user_obj = message.from_user or message.sender_chat
        if not user_obj:
            return False
        uid = user_obj.id
        chat_id = message.chat.id
        return bool(
            uid == OWNER_ID
            or (
                uid in user_data
                and (
                    user_data[uid].get("is_auth", False)
                    or user_data[uid].get("is_sudo", False)
                    or user_data[uid].get("is_premium", False)
                )
            )
            or (chat_id in user_data and user_data[chat_id].get("is_auth", False))
            or config_dict.get("SEND_TO_PM", True)
            or message.chat.type == ChatType.PRIVATE
        )

    authorized_uset = create(authorized_uset_filter)

    async def sudo_user(self, _, message):
        user_obj = message.from_user or message.sender_chat
        if not user_obj:
            return False
        uid = user_obj.id
        return bool(
            uid == OWNER_ID or uid in user_data and user_data[uid].get("is_sudo")
        )

    sudo = create(sudo_user)

    async def blacklist_user(self, _, message):
        user_obj = message.from_user or message.sender_chat
        if not user_obj:
            return False
        uid = user_obj.id
        return bool(
            uid != OWNER_ID and uid in user_data and user_data[uid].get("is_blacklist")
        )

    blacklisted = create(blacklist_user)


# ============================================================================
# 4. BOT UI THEME
# ============================================================================


class _MinimalTheme:
    START_BTN1_NAME = "👑 𝐎ᴡɴᴇʀ"
    START_BTN1_URL = "https://t.me/Sunil_Sharma_2_0_Bot"
    START_BTN2_NAME = "📢 𝐔ᴘᴅᴀᴛᴇs"
    START_BTN2_URL = "https://t.me/SSBotsUpdates"
    START_MSG = (
        "✨ <b>𝐖ᴇʟᴄᴏᴍᴇ 𝐓ᴏ 𝐒ᴀᴠᴇ 𝐑ᴇsᴛʀɪᴄᴛᴇᴅ 𝐂ᴏɴᴛᴇɴᴛ 𝐁ᴏᴛ</b> ✨\n\n"
        "🚀 <i>I can save restricted posts, videos, documents & albums from Private/Public Telegram Channels & Groups directly to Telegram or your Personal Google Drive!</i>\n\n"
        "┏━━━━━━━━━━━━━━━━━━━━━━┓\n"
        "┃ ⚡ <b>𝐅ᴀsᴛ 𝐌𝐓𝐏ʀᴏᴛᴏ 𝐃ᴏᴡɴʟᴏᴀᴅ</b>\n"
        "┃ 📦 <b>𝐔ᴘ 𝐓ᴏ 4𝐆𝐁 𝐓ᴇʟᴇɢʀᴀᴍ 𝐔ᴘʟᴏᴀᴅ</b>\n"
        "┃ ☁️ <b>𝐏ᴇʀsᴏɴᴀʟ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ</b>\n"
        "┃ 🗂️ <b>10-𝐅ɪʟᴇ 𝐒ᴇǫᴜᴇɴᴛɪᴀʟ 𝐁ᴀᴛᴄʜ</b>\n"
        "┃ ✨ <b>𝐅ᴀsᴛ 𝐌ᴇᴛᴀᴅᴀᴛᴀ & 𝐀ᴜᴛᴏ 𝐑ᴇɴᴀᴍᴇ</b>\n"
        "┗━━━━━━━━━━━━━━━━━━━━━━┛\n\n"
        "💡 <b>Send any <code>https://t.me/...</code> post link or use the menu buttons below to manage your account!</b>"
    )
    ABOUT_MSG = (
        "ℹ️ <b><u>𝐀ʙᴏᴜᴛ 𝐒ᴀᴠᴇ 𝐑ᴇsᴛʀɪᴄᴛᴇᴅ 𝐂ᴏɴᴛᴇɴᴛ 𝐁ᴏᴛ</u></b>\n\n"
        "┎ 🤖 <b>𝐁ᴏᴛ 𝐓ʏᴘᴇ :</b> <code>Save Restricted Content & Media Saver</code>\n"
        "┠ ⚡ <b>𝐄ɴɢɪɴᴇ :</b> <code>Pyrogram v2 4GB MTProto + Multi-Session Bridge</code>\n"
        "┠ 📤 <b>𝐔ᴘʟᴏᴀᴅ 𝐌ᴏᴅᴇs :</b> <code>Telegram (Up to 4GB) & Personal Google Drive</code>\n"
        "┠ 🗂️ <b>𝐁ᴀᴛᴄʜ 𝐌ᴏᴅᴇ :</b> <code>Up to 10 Files Sequential Queue (VIP)</code>\n"
        "┠ ✨ <b>𝐏ʀᴏ 𝐓ᴏᴏʟs :</b> <code>Fast Stream-Copy Metadata, Video Cover, Thumbnail, Auto-Rename, Prefix/Suffix, Custom Caption & Dump Channel</code>\n"
        "┠ 🔐 <b>𝐏ʀɪᴠᴀᴄʏ :</b> <code>Fernet-Encrypted Personal Session (/gensession)</code>\n"
        "┖ 🛡️ <b>𝐒ᴀғᴇᴛʏ :</b> <code>3-Layer Anti-Ban & FloodWait Protection</code>\n\n"
        "🆓 <b>𝐅ʀᴇᴇ 𝐏ʟᴀɴ :</b> <code>10 Files/Day (Max 2GB, Single Link)</code>\n"
        "💎 <b>𝐕𝐈𝐏 𝐏ʟᴀɴ :</b> <code>Unlimited Files/Day, 4GB Upload, 10-File Batch & GDrive</code>"
    )

    RESTART_SUCCESS = (
        "╭───═[ 🔄 <b>𝐑𝐄𝐒𝐓𝐀𝐑𝐓𝐄𝐃</b> ]═───⋗\n"
        "├• 📅 <b>𝐃ᴀᴛᴇ :</b> <code>{date}</code>\n"
        "├• ⏰ <b>𝐓ɪᴍᴇ :</b> <code>{time}</code>\n"
        "├• 🌐 <b>𝐓ɪᴍᴇ𝐙ᴏɴᴇ :</b> <code>Asia/Kolkata</code>\n"
        "╰───═[ ✅ <b>𝐁ᴏᴛ 𝐎ɴʟɪɴᴇ</b> ]═───⋗"
    )
    RESTARTING = "🔄 <i>𝐁ᴏᴛ 𝐑ᴇsᴛᴀʀᴛɪɴɢ... 𝐏ʟᴇᴀsᴇ 𝐖ᴀɪᴛ!</i>"

    PING = "⚡ <i>Checking Bot Response Speed...</i>"
    PING_VALUE = "🏓 <b>𝐏ᴏɴɢ!</b> <code>{value} ms</code>"

    ST_HEADER = (
        "╭───═[ 📊 <b>{section_name}</b> ]═───⋗\n"
        "│\n"
        "{stats_body}\n"
        "│\n"
        "╰───═[ ⚡ <b>𝐒ᴀᴠᴇ𝐑ᴇsᴛʀɪᴄᴛ</b> ]═───⋗"
    )
    BOT_STATS = (
        "├• ⏱ <b>𝐁ᴏᴛ 𝐔ᴘᴛɪᴍᴇ :</b> <code>{bot_uptime}</code>\n"
        "├• 🖥️ <b>𝐒ʏs 𝐔ᴘᴛɪᴍᴇ :</b> <code>{sys_uptime}</code>\n"
        "├• ⚡ <b>𝐂𝐏𝐔 𝐋ᴏᴀᴅ :</b> <code>[{cpu_bar}] {cpu}%</code>\n"
        "├• 🧠 <b>𝐑𝐀𝐌 𝐔sᴇ :</b> <code>[{ram_bar}] {ram}%</code>\n"
        "│   ╰┈➤ <i>{ram_u} used of {ram_t} (Free: {ram_f})</i>\n"
        "├• 💿 <b>𝐃ɪsᴋ 𝐒ᴘᴀᴄᴇ :</b> <code>[{disk_bar}] {disk}%</code>\n"
        "│   ╰┈➤ <i>{disk_u} used of {disk_t} (Free: {disk_f})</i>\n"
        "├• 📥 <b>𝐓ᴏᴛᴀʟ 𝐃𝐋 :</b> <code>{dl}</code>\n"
        "├• 📤 <b>𝐓ᴏᴛᴀʟ 𝐔𝐋 :</b> <code>{ul}</code>"
    )
    close = "❌ 𝐂ʟᴏsᴇ"

    L_LOG_START = (
        "🟢 <b><u>𝐓ᴀsᴋ 𝐒ᴛᴀʀᴛᴇᴅ</u></b>\n\n"
        "┎ 👤 <b>𝐔sᴇʀ :</b> {mention} (<code>{uid}</code>)\n"
        "┖ 🔗 <b>𝐒ᴏᴜʀᴄᴇ :</b> <a href='{msg_link}'>𝐂ʟɪᴄᴋ 𝐇ᴇʀᴇ</a>"
    )

    GDRIVE_DONE = (
        "☁️ <b><u>𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ 𝐔ᴘʟᴏᴀᴅ 𝐂ᴏᴍᴘʟᴇᴛᴇ</u></b>\n\n"
        "┎ 📂 <b>𝐍ᴀᴍᴇ :</b> <code>{Name}</code>\n"
        "┠ 📦 <b>𝐒ɪᴢᴇ :</b> <code>{Size}</code>\n"
        "┠ ⚙️ <b>𝐄ɴɢɪɴᴇ :</b> <code>{Engine}</code>\n"
        "┠ 🗂️ <b>𝐓ʏᴘᴇ :</b> <code>{In}</code>\n"
        "┠ 📑 <b>𝐅ɪʟᴇs :</b> <code>{M_emic}</code>\n"
        "┠ ⏱ <b>𝐓ɪᴍᴇ :</b> <code>{Time}</code>\n"
        "┖ 👤 <b>𝐁ʏ :</b> {User} (<code>{Uid}</code>)"
    )
    CLOUD_LINK = "☁️ 𝐃ʀɪᴠᴇ 𝐋ɪɴᴋ"
    INDEX_LINK_F = "⚡ 𝐈ɴᴅᴇx 𝐋ɪɴᴋ"
    INDEX_LINK_D = "📁 𝐅ᴏʟᴅᴇʀ 𝐈ɴᴅᴇx"

    LEECH_DONE = (
        "✅ <b><u>𝐓ᴇʟᴇɢʀᴀᴍ 𝐔ᴘʟᴏᴀᴅ 𝐂ᴏᴍᴘʟᴇᴛᴇ</u></b>\n\n"
        "┎ 📂 <b>𝐍ᴀᴍᴇ :</b> <code>{Name}</code>\n"
        "┠ 📦 <b>𝐒ɪᴢᴇ :</b> <code>{Size}</code>\n"
        "┠ ⚙️ <b>𝐄ɴɢɪɴᴇ :</b> <code>{Engine}</code>\n"
        "┠ 📑 <b>𝐓ᴏᴛᴀʟ 𝐅ɪʟᴇs :</b> <code>{Total}</code>\n"
        "┠ ⚠️ <b>𝐂ᴏʀʀᴜᴘᴛᴇᴅ :</b> <code>{Corrupt}</code>\n"
        "┠ ⏱ <b>𝐓ɪᴍᴇ :</b> <code>{Time}</code>\n"
        "┖ 👤 <b>𝐁ʏ :</b> {User} (<code>{Uid}</code>)"
    )
    LEECH_FILES = "📎 <b><u>𝐔ᴘʟᴏᴀᴅᴇᴅ 𝐅ɪʟᴇs :</u></b>\n{Files}"
    BOT_PM = "📥 𝐎ᴘᴇɴ 𝐁ᴏᴛ 𝐏𝐌"

    STATUS_DATA = (
        "💎 TITLE :- {Name}\n\n"
        "╭────────────────⋗ \n"
        "├• 📊 Status : {Status}\n"
        "├• 🧬 {Bar} {Pct}\n"
        "├• ⚡ 𝐒ᴘᴇᴇᴅ : {Speed} \n"
        "├• 📦 𝐃ᴏɴᴇ : {Processed} of {Size}\n"
        "├• ⏱ 𝐄ʟᴀᴘsᴇᴅ : {Elapsed} \n"
        "├• ⏳ 𝐄𝐓𝐀 : {Eta}\n"
        "{BatchLine}"
        "├• 👤 𝐔sᴇʀ : {User} ({Uid})\n"
        "├• ❌ {Cancel}\n"
        "╰──────────────────⋗\n\n"
    )
    STATUS_FIX = (
        "╭───═[ 📈 𝐁ᴏᴛ 𝐓ᴀsᴋ 𝐒ᴛᴀᴛs ]═───⋗\n"
        "├• 🚀 𝐓ᴏᴛᴀʟ 𝐑ᴜɴɴɪɴɢ 𝐓ᴀsᴋs : {Tasks}\n"
        "├• 📥 𝐃𝐋 : {DlCount} | 📤 𝐔𝐋 : {UlCount} | ✂️ 𝐒ᴘʟɪᴛ : {SplitCount}\n"
        "╰──────────────────────⋗\n\n"
    )
    STATUS_FOOTER = '━✦❘༻  𝐏𝐨ᴡᴇʀᴇᴅ 𝐁ʏ : <a href="https://t.me/SSBotsUpdates">𝐒𝐒 𝐁ᴏᴛs</a> ༺❘✦━'
    STOP_BOT = (
        "🛑 <b><u>𝐓ᴀsᴋ 𝐒ᴛᴏᴘᴘᴇᴅ / 𝐅ᴀɪʟᴇᴅ</u></b>\n\n"
        "┎ 👤 <b>𝐔sᴇʀ :</b> {u_men}\n"
        "┠ ⚙️ <b>𝐌ᴏᴅᴇ :</b> {mode}\n"
        "┖ ⚠️ <b>𝐑ᴇᴀsᴏɴ :</b> <i>{error}</i>"
    )
    NO_ACTIVE_DL = (
        "📭 <b>𝐍ᴏ 𝐀ᴄᴛɪᴠᴇ 𝐓ᴀsᴋs 𝐑ᴜɴɴɪɴɢ!</b>\n\n"
        "┎ ⚡ <b>𝐂𝐏𝐔 :</b> <code>{cpu}%</code> | 🧠 <b>𝐑𝐀𝐌 :</b> <code>{ram}%</code>\n"
        "┖ 💿 <b>𝐅ʀᴇᴇ 𝐃ɪsᴋ :</b> <code>{free}</code> ({free_p}%) | ⏱ <b>𝐔ᴘᴛɪᴍᴇ :</b> <code>{uptime}</code>"
    )

    prev = "⏪ 𝐏ʀᴇᴠ"
    refresh = "🔄 𝐑ᴇғʀᴇsʜ\n{Page}"
    next = "𝐍ᴇxᴛ ⏩"
    st_close = "❌ 𝐂ʟᴏsᴇ"


_THEME = _MinimalTheme()


def BotTheme(var_name, **format_vars):
    text = getattr(_THEME, var_name, None)
    if text is None:
        return ""
    if format_vars:
        try:
            return text.format_map(_SafeDict(format_vars))
        except Exception:
            return text
    return text


class _SafeDict(dict):
    def __missing__(self, key):
        return "{" + str(key) + "}"


# ============================================================================
# 5. HELP MESSAGES & COMMAND GUIDES
# ============================================================================

MIRROR_HELP_MESSAGE = (
    "<b><u>☁️ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ 𝐒ᴀᴠᴇ 𝐆ᴜɪᴅᴇ</u></b>",
    """<b><u>☁️ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ 𝐔ᴘʟᴏᴀᴅ (𝐕𝐈𝐏 𝐅ᴇᴀᴛᴜʀᴇ):</u></b>

• <code>/gdrive [t.me_link]</code> — Save any restricted Telegram message/media directly to your Personal Google Drive.
• <code>/gd [t.me_link] -n NewName.mkv</code> — Save with a custom filename.
• <code>/gd [t.me_link] -i 5</code> — Batch save 5 consecutive posts (VIP Only, max 10).
• <code>/gd -b</code> — Reply to a text message with multiple <code>t.me</code> links (up to 10).

<b>⚙️ Setup in <code>/usetting</code> → Google Drive Tools:</b>
1. Upload your <code>token.pickle</code>
2. Set your <code>GDRIVE_ID</code> (Folder ID)
3. (Optional) Set your <code>INDEX_URL</code>""",
)


def get_leech_help_message(cmd="/dl"):
    return (
        f"<b>🔒 <u>𝐒ᴀᴠᴇ 𝐑ᴇsᴛʀɪᴄᴛᴇᴅ 𝐂ᴏɴᴛᴇɴᴛ ({escape(cmd)})</u></b>\n\n"
        f"<b>📌 <u>𝐔sᴀɢᴇ :</u></b>\n"
        f"• <code>{escape(cmd)} https://t.me/channel/100</code>\n"
        f"• <code>{escape(cmd)} https://t.me/c/123456789/55</code>\n"
        f"• <i>Or simply send any <code>https://t.me/...</code> link directly in Bot PM!</i>\n\n"
        f"<b>👑 <u>𝐕𝐈𝐏 𝐁ᴀᴛᴄʜ 𝐌ᴏᴅᴇ (𝐔ᴘ ᴛᴏ 10 𝐅ɪʟᴇs):</u></b>\n"
        f"• <code>{escape(cmd)} https://t.me/c/123456789/100 -i 10</code>\n"
        f"• <code>{escape(cmd)} https://t.me/c/123456789/100-109</code>\n"
        f"• Reply <code>{escape(cmd)} -b</code> to a list of links\n\n"
        f"<i>🔑 For private channels where the bot isn't an admin, add your User Session in <code>/usetting</code> or generate one via <code>/gensession</code>.</i>"
    )


def get_mirror_help_message(cmd="/gdrive"):
    return (
        f"<b>☁️ <u>𝐒ᴀᴠᴇ 𝐓ᴏ 𝐏ᴇʀsᴏɴᴀʟ 𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ ({escape(cmd)})</u></b>\n\n"
        f"<b>📌 <u>𝐔sᴀɢᴇ (𝐕𝐈𝐏 𝐎ɴʟʏ):</u></b>\n"
        f"• <code>{escape(cmd)} https://t.me/channel/100</code>\n"
        f"• <code>{escape(cmd)} https://t.me/c/123456789/55 -n Movie.mkv</code>\n"
        f"• <code>{escape(cmd)} https://t.me/c/123456789/100 -i 10</code>\n\n"
        f"<b>⚙️ <u>𝐑ᴇǫᴜɪʀᴇᴅ 𝐒ᴇᴛᴜᴘ :</u></b>\n"
        f"Open <code>/usetting</code> → <b>🚀 Advance Setting</b> → <b>☁️ Google Drive</b> and add your <code>token.pickle</code> & <code>GDRIVE_ID</code>."
    )


def get_all_args_message(cmd="/dl"):
    return (
        f"<b>📖 <u>𝐀ʟʟ 𝐀ʀɢᴜᴍᴇɴᴛs 𝐅ᴏʀ {escape(cmd)}</u></b>\n\n"
        f"• <code>-n NewName.ext</code> : Custom filename\n"
        f"• <code>-i 5</code> : Batch save up to 10 consecutive messages (VIP)\n"
        f"• <code>-b</code> : Reply to multiple newline-separated links (VIP)\n"
        f"• <code>-m FolderName</code> : Group multiple files into a single folder\n"
        f"• <code>-j</code> : Join split <code>.001, .002</code> files before upload\n"
        f"• <code>-t https://.../thumb.jpg</code> : Custom thumbnail URL/TG link\n"
        f"• <code>-ud -100123456789</code> : Upload to custom Dump Channel ID (VIP)\n"
        f"• <code>-id DriveFolderID</code> : Custom Google Drive Folder ID (VIP)\n"
        f"• <code>-index https://...</code> : Custom Google Drive Index URL (VIP)"
    )


help_string = [
    # [0] Basic Commands
    """<b><u>⚡ 𝐁ᴀsɪᴄ 𝐒ᴀᴠᴇ 𝐂ᴏᴍᴍᴀɴᴅs</u></b>

• <b>Direct Link:</b> Send any <code>https://t.me/...</code> link directly to save it to Telegram.
• <code>/dl [t.me_link]</code> : Download & save restricted Telegram post to Telegram.
• <code>/gdrive</code> or <code>/gd [t.me_link]</code> : Save restricted Telegram post to Personal Google Drive (VIP).
• <code>/status</code> : View live download/upload progress.
• <code>/cancel</code> : Cancel your active task.""",
    # [1] User Commands
    """<b><u>👤 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs & 𝐕𝐈𝐏 𝐏ʟᴀɴ</u></b>

• <code>/usetting</code> or <code>/us</code> : Open the 14-Feature User Control Panel:
  1. Upload Mode (Video / Document)
  2. Default Destination (Telegram / Personal Google Drive)
  3. Custom Thumbnail
  4. Leech Split Size & FFmpeg/Binary Split
  5. Equal Splits & Media Group Album
  6. Custom Caption & Auto Captions (VIP)
  7. Prefix, Suffix & Remove Words
  8. Smart Auto-Rename (Auto & Custom Pattern)
  9. Fast Video/Audio Metadata Editor (VIP)
  10. Video Attachment Cover Image (VIP)
  11. Personal Dump Channel (VIP)
  12. Personal Google Drive (token.pickle, Drive ID, Index URL) (VIP)
  13. Encrypted User Session String
• <code>/gensession</code> : Generate your Pyrogram Session String safely inside the bot.
• <code>/myplan</code> : Check your daily quota & VIP subscription status.""",
    # [2] Owner & Sudo Commands
    """<b><u>👑 𝐎ᴡɴᴇʀ & 𝐒ᴜᴅᴏ 𝐀ᴅᴍɪɴ 𝐂ᴏᴍᴍᴀɴᴅs</u></b>

• <code>/bsetting</code> : Bot configuration panel.
• <code>/vip [user_id] [days]</code> : Grant VIP Premium access.
• <code>/rmvip [user_id]</code> : Revoke VIP Premium access.
• <code>/vips</code> : List all active VIP users.
• <code>/resetquota [user_id|all]</code> : Reset daily free task quota.
• <code>/addsudo</code> / <code>/rmsudo</code> : Manage sudo admins.
• <code>/blacklist</code> / <code>/unblacklist</code> / <code>/blacklisted</code> : Ban/unban users.
• <code>/broadcast</code> : Broadcast message to all PM users.
• <code>/log</code> / <code>/restart</code> : View logs & restart bot.""",
    # [3] Misc Commands
    """<b><u>🛠️ 𝐌ɪsᴄᴇʟʟᴀɴᴇᴏᴜs 𝐂ᴏᴍᴍᴀɴᴅs</u></b>

• <code>/stats</code> : View Bot, System & Disk statistics.
• <code>/ping</code> : Check bot response latency.
• <code>/help</code> : Open this interactive help menu.""",
]


# ============================================================================
# 6. LIVE TASK STATUS CLASSES
# ============================================================================


def get_readable_file_size(size_in_bytes):
    if size_in_bytes is None:
        return "0B"
    index = 0
    while size_in_bytes >= 1024 and index < len(SIZE_UNITS) - 1:
        size_in_bytes /= 1024
        index += 1
    return (
        f"{size_in_bytes:.2f}{SIZE_UNITS[index]}"
        if index > 0
        else f"{int(size_in_bytes)}B"
    )


def get_readable_time(seconds, full_time=False):
    periods = [
        ("millennium", 31536000000),
        ("century", 3153600000),
        ("decade", 315360000),
        ("year", 31536000),
        ("month", 2592000),
        ("week", 604800),
        ("day", 86400),
        ("hour", 3600),
        ("minute", 60),
        ("second", 1),
    ]
    result = ""
    for period_name, period_seconds in periods:
        if seconds >= period_seconds:
            period_value, seconds = divmod(seconds, period_seconds)
            plural_suffix = "s" if period_value > 1 else ""
            result += f"{int(period_value)} {period_name}{plural_suffix} "
            if not full_time:
                break
    return result.strip()


class MirrorStatus:
    STATUS_UPLOADING = "Upload"
    STATUS_DOWNLOADING = "Download"
    STATUS_SPLITTING = "Split"


class TelegramStatus:
    def __init__(self, obj, size, message, gid, status, upload_details):
        self.__obj = obj
        self.__size = size
        self.__gid = gid
        self.__status = status
        self.upload_details = upload_details
        self.message = message

    def processed_bytes(self):
        return get_readable_file_size(self.__obj.processed_bytes)

    def size(self):
        return get_readable_file_size(self.__size)

    def status(self):
        if self.__status == "dl":
            return MirrorStatus.STATUS_DOWNLOADING
        return MirrorStatus.STATUS_UPLOADING

    def name(self):
        return self.__obj.name

    def progress(self):
        try:
            progress_raw = self.__obj.processed_bytes / self.__size * 100
        except Exception:
            progress_raw = 0
        return f"{round(progress_raw, 2)}%"

    def speed(self):
        return f"{get_readable_file_size(self.__obj.speed)}/s"

    def eta(self):
        try:
            seconds = (self.__size - self.__obj.processed_bytes) / self.__obj.speed
            return get_readable_time(seconds)
        except Exception:
            return "-"

    def gid(self):
        return self.__gid

    def download(self):
        return self.__obj

    def eng(self):
        return "Pyrogram v2"


class GdriveStatus:
    def __init__(self, obj, size, message, gid, status, upload_details):
        self.__obj = obj
        self.__size = size
        self.__gid = gid
        self.__status = status
        self.upload_details = upload_details
        self.message = message

    def processed_bytes(self):
        return get_readable_file_size(self.__obj.processed_bytes)

    def size(self):
        return get_readable_file_size(self.__size)

    def status(self):
        if self.__status == "up":
            return MirrorStatus.STATUS_UPLOADING
        elif self.__status == "dl":
            return MirrorStatus.STATUS_DOWNLOADING
        return MirrorStatus.STATUS_UPLOADING

    def name(self):
        return self.__obj.name

    def gid(self):
        return self.__gid

    def progress_raw(self):
        try:
            return self.__obj.processed_bytes / self.__size * 100
        except Exception:
            return 0

    def progress(self):
        return f"{round(self.progress_raw(), 2)}%"

    def speed(self):
        return f"{get_readable_file_size(self.__obj.speed)}/s"

    def eta(self):
        try:
            seconds = (self.__size - self.__obj.processed_bytes) / self.__obj.speed
            return get_readable_time(seconds)
        except Exception:
            return "-"

    def download(self):
        return self.__obj

    def eng(self):
        return "Google Drive API"


class SplitStatus:
    def __init__(self, name, size, gid, listener):
        self.__name = name
        self.__gid = str(gid)
        self.__size = size
        self.__listener = listener
        self.upload_details = listener.upload_details
        self.message = listener.message

    def gid(self):
        return self.__gid

    def progress(self):
        return "0%"

    def speed(self):
        return "0B/s"

    def name(self):
        return self.__name

    def size(self):
        return get_readable_file_size(self.__size)

    def eta(self):
        return "0s"

    def status(self):
        return MirrorStatus.STATUS_SPLITTING

    def processed_bytes(self):
        return "0B"

    def download(self):
        return self

    async def cancel_download(self):
        LOGGER.info(f"Cancelling Split: {self.__name}")
        self.__listener.is_cancelled = True
        if self.__listener.suproc is not None and self.__listener.suproc != "cancelled":
            try:
                self.__listener.suproc.kill()
            except Exception:
                pass
        else:
            self.__listener.suproc = "cancelled"
        await self.__listener.onUploadError("Splitting stopped by user!")

    def eng(self):
        return "FFmpeg Split"


# ============================================================================
# 7. CORE BOT UTILITIES
# ============================================================================


class setInterval:
    def __init__(self, interval, action):
        self.interval = interval
        self.action = action
        self._threadsafe = False
        try:
            self.task = create_task(self.__set_interval())
        except RuntimeError:
            self._threadsafe = True
            self.task = run_coroutine_threadsafe(self.__set_interval(), bot.loop)

    async def __set_interval(self):
        while True:
            await sleep(self.interval)
            res = self.action()
            if hasattr(res, "__await__"):
                await res

    def cancel(self):
        if self.task:
            if self._threadsafe:
                bot.loop.call_soon_threadsafe(self.task.cancel)
            else:
                self.task.cancel()


async def getDownloadByGid(gid):
    gid_str = str(gid or "").strip()
    if not gid_str:
        return None
    async with download_dict_lock:
        for uid, dl in list(download_dict.items()):
            dl_gid = str(dl.gid())
            if (
                dl_gid == gid_str
                or dl_gid.startswith(gid_str)
                or gid_str.startswith(dl_gid[:12])
                or str(uid) == gid_str
            ):
                return dl
    return None


async def getAllDownload(req_status, user_id=None):
    dls = []
    req_low = str(req_status or "all").lower()
    async with download_dict_lock:
        for dl in list(download_dict.values()):
            if user_id:
                u_obj = getattr(dl.message, "from_user", None) or getattr(dl.message, "sender_chat", None)
                if not u_obj or user_id != u_obj.id:
                    continue
            status = str(dl.status() or "").lower()
            if req_low in ("all", status):
                dls.append(dl)
    return dls


def is_url(url):
    return bool(re_match(URL_REGEX, str(url or "")))


def is_gdrive_link(url):
    return "drive.google.com" in str(url or "")


def is_telegram_link(url):
    return bool(re_match(TG_LINK_STRICT_REGEX, str(url or "").strip()))


def extract_link_from_message(msg):
    if not msg:
        return ""
    text = msg.text or msg.caption or ""
    if text:
        tg_m = re_search(TG_LINK_STRICT_REGEX, text)
        if tg_m:
            return tg_m.group(0)
        url_m = re_search(r"https?://\S+", text)
        if url_m:
            return url_m.group(0).rstrip(").,]}>\"'")
    for entities_attr in ("entities", "caption_entities"):
        entities = getattr(msg, entities_attr, None) or []
        for ent in entities:
            ent_url = getattr(ent, "url", None)
            if ent_url and (is_telegram_link(ent_url) or is_url(ent_url)):
                return ent_url.strip()
    reply_markup = getattr(msg, "reply_markup", None)
    if reply_markup and getattr(reply_markup, "inline_keyboard", None):
        for row in reply_markup.inline_keyboard:
            for btn in row:
                btn_url = getattr(btn, "url", None)
                if btn_url and (is_telegram_link(btn_url) or is_url(btn_url)):
                    return btn_url.strip()
    return ""


def get_progress_bar_string(pct):
    pct = float(str(pct).strip("%"))
    p = min(max(pct, 0), 100)
    cFull = min(12, int(p * 12 // 100))
    cPart = int((p * 12 % 100) / (100 / 7)) if cFull < 12 else 0
    p_str = "■" * cFull
    if cFull < 12 and cPart > 0:
        p_str += ["▤", "▥", "▦", "▧", "▨", "▩", "■"][min(cPart - 1, 6)]
    p_str += "□" * max(0, 12 - len(p_str))
    return f"[{p_str}]"


def normalize_tg_username_or_url(raw_val: str, default_url: str = "https://t.me/Sunil_Sharma_2_0_Bot") -> str:
    val = str(raw_val or "").strip()
    if not val:
        return default_url
    for prefix in ("https://t.me/", "http://t.me/", "https://telegram.me/", "http://telegram.me/", "t.me/", "telegram.me/"):
        if val.lower().startswith(prefix):
            val = val[len(prefix):]
            break
    val = val.strip().lstrip("@").split("/")[0].split("?")[0].strip()
    if not val:
        return default_url
    return f"https://t.me/{val}"


def get_owner_button_url() -> str:
    owner_uname = str(config_dict.get("OWNER_USERNAME", "") or "").strip()
    if owner_uname:
        return normalize_tg_username_or_url(owner_uname)
    btn1_url = str(config_dict.get("START_BTN1_URL", "") or "").strip()
    if btn1_url:
        return normalize_tg_username_or_url(btn1_url)
    cached = bot_cache.get("owner_tg_url")
    if cached:
        return cached
    return BotTheme("START_BTN1_URL")


async def send_log_channel_msg(text: str, buttons=None):
    raw_log = config_dict.get("LOG_CHANNEL") or getattr(bot_state, "LOG_CHANNEL", "")
    if not raw_log:
        return None
    try:
        for token in str(raw_log).split():
            ch_str = token.split(":")[0].strip()
            if not ch_str:
                continue
            chat_id = int(ch_str) if ch_str.lstrip("-").isdigit() else ch_str
            await bot.send_message(
                chat_id=chat_id,
                text=strip_html_custom_emojis(text),
                disable_web_page_preview=True,
                disable_notification=True,
                reply_markup=buttons,
            )
    except Exception as e:
        LOGGER.warning(f"Failed to send update to LOG_CHANNEL ({raw_log}): {e}")


def build_home_menu(user_id: int):
    buttons = ButtonMaker()
    buttons.ibutton("📖 𝐇ᴇʟᴘ", f"srbot {user_id} guide home")
    buttons.ibutton("ℹ️ 𝐀ʙᴏᴜᴛ", f"srbot {user_id} home about")
    buttons.ibutton("⚙️ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs", f"srbot {user_id} home uset")
    buttons.ibutton("💎 𝐌ʏ 𝐏ʟᴀɴs", f"srbot {user_id} home myplan")
    buttons.ibutton("📊 𝐁ᴏᴛ 𝐒ᴛᴀᴛs", f"srbot {user_id} stats home")
    buttons.ibutton("🔐 𝐆ᴇɴ 𝐒ᴇssɪᴏɴ", f"srbot {user_id} home gensess")

    if user_id == OWNER_ID or user_data.get(user_id, {}).get("is_sudo"):
        buttons.ibutton("🛠️ 𝐁ᴏᴛ 𝐒ᴇᴛᴛɪɴɢs", f"srbot {user_id} home bset")
        buttons.ibutton("🔄 𝐑ᴇsᴛᴀʀᴛ 𝐁ᴏᴛ", f"srbot {user_id} home restart")

    b1_name = config_dict.get("START_BTN1_NAME") or BotTheme("START_BTN1_NAME")
    b1_url = get_owner_button_url()
    b2_name = config_dict.get("START_BTN2_NAME") or BotTheme("START_BTN2_NAME")
    b2_url = config_dict.get("START_BTN2_URL") or BotTheme("START_BTN2_URL")
    if b1_name and b1_url:
        buttons.ubutton(b1_name, b1_url, position="l_body")
    if b2_name and b2_url:
        buttons.ubutton(b2_name, b2_url, position="l_body")

    buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
    return buttons.build_menu(b_cols=2, lb_cols=2, f_cols=1)


async def get_stats(event, key="home"):
    user_obj = getattr(event, "from_user", None) or getattr(event, "sender_chat", None)
    user_id = user_obj.id if user_obj else 0
    btns = ButtonMaker()
    btns.ibutton("🔄 𝐑ᴇғʀᴇsʜ", f"srbot {user_id} stats {key}")
    btns.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main")
    btns.ibutton(BotTheme("close"), f"srbot {user_id} close", position="footer")
    total, used, free, disk = disk_usage("/")
    memory = virtual_memory()
    cpu_val = await sync_to_async(cpu_percent, interval=0.2)
    net_io = net_io_counters()
    stats = BotTheme(
        "BOT_STATS",
        bot_uptime=get_readable_time(time() - botStartTime),
        sys_uptime=get_readable_time(time() - boot_time()),
        cpu=cpu_val,
        cpu_bar=get_progress_bar_string(cpu_val),
        ram=memory.percent,
        ram_bar=get_progress_bar_string(memory.percent),
        ram_u=get_readable_file_size(memory.used),
        ram_f=get_readable_file_size(memory.available),
        ram_t=get_readable_file_size(memory.total),
        disk=disk,
        disk_bar=get_progress_bar_string(disk),
        disk_u=get_readable_file_size(used),
        disk_f=get_readable_file_size(free),
        disk_t=get_readable_file_size(total),
        dl=get_readable_file_size(net_io.bytes_recv),
        ul=get_readable_file_size(net_io.bytes_sent),
    )
    return (
        BotTheme("ST_HEADER", section_name="𝐁𝐎𝐓 𝐒𝐓𝐀𝐓𝐈𝐒𝐓𝐈𝐂𝐒", stats_body=stats),
        btns.build_menu(2),
    )


def safe_msg_link(msg, fallback=""):
    try:
        if msg and getattr(msg, "chat", None) and msg.chat.type != ChatType.PRIVATE:
            return msg.link
    except Exception:
        pass
    return fallback or f"https://t.me/{bot_state.bot_name or ''}"


STATUS_DISPLAY_MAP = {
    MirrorStatus.STATUS_DOWNLOADING: "Downloading 📥",
    MirrorStatus.STATUS_UPLOADING: "Uploading 📤",
    MirrorStatus.STATUS_SPLITTING: "Splitting ✂️",
}


def safe_user_mention(user_obj):
    if not user_obj:
        return ""
    uid = getattr(user_obj, "id", None)
    first = getattr(user_obj, "first_name", None) or getattr(user_obj, "title", None) or ""
    last = getattr(user_obj, "last_name", None) or ""
    full_name = f"{first} {last}".strip()
    if full_name:
        if uid and getattr(user_obj, "first_name", None) is not None:
            return f"<a href='tg://user?id={uid}'>{escape(str(full_name))}</a>"
        return escape(str(full_name))
    uname = getattr(user_obj, "username", None)
    if uname:
        return f"@{uname}"
    return ""


async def get_readable_message(sid, is_user, page_no=1, status="All", photo=False):
    from admin_vip import is_owner_or_sudo, is_premium_user

    msg = ""
    button = None

    all_bot_tasks = await getAllDownload("all")
    tasks = await getAllDownload(status.lower(), sid if is_user else None)

    STATUS_LIMIT = int(config_dict.get("STATUS_LIMIT") or 5)
    tasks_no = len(tasks)
    total_running_no = len(all_bot_tasks)
    pages = (max(tasks_no, 1) + STATUS_LIMIT - 1) // STATUS_LIMIT
    if page_no > pages:
        page_no = (page_no - 1) % pages + 1
    elif page_no < 1:
        page_no = pages - (abs(page_no) % pages)
    start_position = (page_no - 1) * STATUS_LIMIT

    page_tasks = tasks[start_position : STATUS_LIMIT + start_position]
    batch_map = bot_cache.get("batch_info", {})

    # Calculate queue order across all tasks
    all_gids_order = [str(t.gid()) for t in all_bot_tasks]

    for index, download in enumerate(page_tasks, start=1):
        dl_status = download.status() if status == "All" else status
        status_label = STATUS_DISPLAY_MAP.get(dl_status, f"{dl_status} 📥")
        bar = get_progress_bar_string(download.progress())
        elapsed = get_readable_time(time() - download.upload_details["start_time"])
        msg_user = getattr(download.message, "from_user", None) or getattr(
            download.message, "sender_chat", None
        )
        t_uid = getattr(msg_user, "id", 0)
        short_gid = str(download.gid())[:12]

        # Build queue / VIP batch task number line for this task
        t_is_vip = is_owner_or_sudo(t_uid) or is_premium_user(t_uid)
        try:
            task_pos = all_gids_order.index(str(download.gid())) + 1
        except ValueError:
            task_pos = start_position + index

        u_batch = batch_map.get(t_uid)
        if u_batch and u_batch.get("total", 1) > 1:
            b_curr = u_batch.get("current", 1)
            b_tot = u_batch.get("total", 1)
            batch_line = f"├• 👑 𝐕𝐈𝐏 𝐁ᴀᴛᴄʜ 𝐐ᴜᴇᴜᴇ : #{b_curr:02d} of {b_tot:02d} (Task #{task_pos:02d})\n"
        elif t_is_vip:
            batch_line = f"├• 👑 𝐏ʀᴇᴍɪᴜᴍ 𝐐ᴜᴇᴜᴇ 𝐍ᴏ : #{task_pos:02d} (VIP Priority)\n"
        else:
            batch_line = f"├• 🔢 𝐓ᴀsᴋ 𝐐ᴜᴇᴜᴇ 𝐍ᴏ : #{task_pos:02d}\n"

        msg += BotTheme(
            "STATUS_DATA",
            Name=escape(f"{download.name()}"),
            Type=download.upload_details["mode"],
            Link=safe_msg_link(
                download.message,
                getattr(download, "source_url", "") or f"https://t.me/{bot_state.bot_name or ''}",
            ),
            Status=status_label,
            Bar=bar,
            Pct=download.progress(),
            Processed=download.processed_bytes(),
            Size=download.size(),
            Eta=download.eta() or "-",
            Speed=download.speed(),
            Elapsed=elapsed or "1 second",
            BatchLine=batch_line,
            Engine=download.eng(),
            Upload=download.upload_details["mode"],
            User=safe_user_mention(msg_user),
            Uid=t_uid,
            Cancel=f"/{BotCommands.CancelMirror}_{short_gid}",
        )

    if len(msg) == 0:
        if status == "All":
            return None, None
        else:
            msg = f"<b>No Active {status} Tasks!</b>\n\n"

    # Build Inline Cancel & Navigation Buttons below the status message
    buttons = ButtonMaker()
    for idx, download in enumerate(page_tasks, start=1):
        short_gid = str(download.gid())[:12]
        if len(page_tasks) == 1:
            buttons.ibutton(
                "❌ 𝐂ᴀɴᴄᴇʟ 𝐓ᴀsᴋ",
                f"status {sid} cancel {short_gid}",
                position="header",
            )
        else:
            t_num = start_position + idx
            buttons.ibutton(
                f"❌ 𝐂ᴀɴᴄᴇʟ #{t_num:02d} ({short_gid[:6]})",
                f"status {sid} cancel {short_gid}",
                position="header",
            )

    if len(tasks) > STATUS_LIMIT:
        if not is_user:
            buttons.ibutton("📜", "status 0 ov")
        buttons.ibutton(
            BotTheme("prev"), f"status {sid} pre {page_no} {status}"
        )
        buttons.ibutton(
            BotTheme("refresh", Page=f"{page_no}/{pages}"),
            f"status {sid} ref {page_no} {status}",
        )
        buttons.ibutton(
            BotTheme("next"), f"status {sid} nex {page_no} {status}"
        )
    else:
        buttons.ibutton(
            "🔄 𝐑ᴇғʀᴇsʜ",
            f"status {sid} ref {page_no} {status}",
        )
    buttons.ibutton(
        BotTheme("st_close"), f"status {sid} cls"
    )
    h_cols = 1 if len(page_tasks) == 1 else 2
    b_cols = 2 if len(tasks) <= STATUS_LIMIT else 4
    button = buttons.build_menu(b_cols=b_cols, h_cols=h_cols, f_cols=2)

    if config_dict.get("BOT_MAX_TASKS"):
        bmax_task = f"/{int(config_dict['BOT_MAX_TASKS']):02d}"
    else:
        bmax_task = ""

    dl_speed = 0
    up_speed = 0
    dl_count = 0
    ul_count = 0
    split_count = 0

    for d in all_bot_tasks:
        tstatus = d.status()
        spd = d.speed()
        val = 0
        try:
            num = float(re_sub(r"[^0-9.]", "", spd))
            if "GB" in spd:
                val = num * 1024**3
            elif "MB" in spd:
                val = num * 1024**2
            elif "KB" in spd:
                val = num * 1024
            else:
                val = num
        except Exception:
            val = 0
        if tstatus == MirrorStatus.STATUS_DOWNLOADING:
            dl_speed += val
            dl_count += 1
        elif tstatus == MirrorStatus.STATUS_UPLOADING:
            up_speed += val
            ul_count += 1
        elif tstatus == MirrorStatus.STATUS_SPLITTING:
            split_count += 1

    try:
        free_disk = get_readable_file_size(disk_usage(DOWNLOAD_DIR).free)
    except Exception:
        free_disk = get_readable_file_size(disk_usage("/").free)

    msg += BotTheme(
        "STATUS_FIX",
        Tasks=f"{total_running_no:02d}{bmax_task}",
        DlCount=f"{dl_count:02d}",
        UlCount=f"{ul_count:02d}",
        SplitCount=f"{split_count:02d}",
    )
    msg += BotTheme(
        "STATUS_FOOTER",
        cpu=cpu_percent(),
        ram=virtual_memory().percent,
        free=free_disk,
        uptime=get_readable_time(time() - botStartTime),
        dl_speed=f"{get_readable_file_size(dl_speed)}/s",
        up_speed=f"{get_readable_file_size(up_speed)}/s",
    )

    return msg, button


async def turn_page(data):
    sid = int(data[1]) if data[1].lstrip("-").isdigit() else 0
    is_user = sid != 0
    action = data[2]
    page_no = int(data[3]) if len(data) > 3 and data[3].lstrip("-").isdigit() else 1
    status = data[4] if len(data) > 4 else "All"
    async with status_reply_dict_lock:
        for key, value in list(status_reply_dict.items()):
            if sid == 0 or key == sid:
                if action == "nex":
                    value[2] += 1
                elif action == "pre":
                    value[2] -= 1
                elif action == "st":
                    value[3] = status
                    value[2] = 1
                break


def update_user_ldata(id_, key=None, value=None):
    exception_keys = [
        "is_sudo",
        "is_auth",
        "is_blacklist",
        "is_premium",
        "premium_expiry",
        "daily_tasks_date",
        "daily_tasks_count",
        "last_task_time",
    ]
    if not key and not value:
        if id_ in user_data:
            updated_data = {
                k: v for k, v in user_data[id_].items() if k in exception_keys
            }
            user_data[id_] = updated_data
        return
    user_data.setdefault(id_, {})
    user_data[id_][key] = value


async def download_image_url(url):
    path = "Images/"
    if not await aiopath.isdir(path):
        await mkdir(path)
    image_name = url.split("/")[-1]
    des_dir = ospath.join(path, image_name)
    async with ClientSession() as session:
        async with session.get(url) as response:
            if response.status == 200:
                async with aiopen(des_dir, "wb") as file:
                    async for chunk in response.content.iter_chunked(1024):
                        await file.write(chunk)
                LOGGER.info(f"Image Downloaded Successfully as {image_name}")
            else:
                LOGGER.error(f"Failed to Download Image from {url}")
                return None
    return des_dir


async def cmd_exec(cmd, shell=False):
    if shell:
        proc = await create_subprocess_shell(cmd, stdout=PIPE, stderr=PIPE)
    else:
        proc = await create_subprocess_exec(*cmd, stdout=PIPE, stderr=PIPE)
    stdout, stderr = await proc.communicate()
    stdout = stdout.decode().strip()
    stderr = stderr.decode().strip()
    return stdout, stderr, proc.returncode


def new_task(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        async def _runner():
            try:
                return await func(*args, **kwargs)
            except Exception:
                LOGGER.error(
                    f"Unhandled error in task {func.__name__}:\n{format_exc()}"
                )

        return bot.loop.create_task(_runner())

    return wrapper


async def sync_to_async(func, *args, wait=True, **kwargs):
    pfunc = partial(func, *args, **kwargs)
    future = bot.loop.run_in_executor(THREADPOOL, pfunc)
    return await future if wait else future


def async_to_sync(func, *args, wait=True, **kwargs):
    future = run_coroutine_threadsafe(func(*args, **kwargs), bot.loop)
    return future.result() if wait else future


def new_thread(func):
    @wraps(func)
    def wrapper(*args, wait=False, **kwargs):
        async def _runner():
            try:
                return await func(*args, **kwargs)
            except Exception:
                LOGGER.error(
                    f"Unhandled error in thread-task {func.__name__}:\n{format_exc()}"
                )

        future = run_coroutine_threadsafe(_runner(), bot.loop)
        return future.result() if wait else future

    return wrapper


async def fetch_user_dumps(user_id):
    if user_settings := user_data.get(user_id, False):
        if dumps := user_settings.get("ldump", False):
            if isinstance(dumps, dict):
                return dumps
    return {}


async def fetch_user_drive_categories(user_id):
    user_settings = user_data.get(user_id) or {}
    raw_categories = user_settings.get("DRIVE_CAT") or {}
    if not isinstance(raw_categories, dict):
        return {}
    normalized = {}
    for name, value in raw_categories.items():
        if isinstance(value, dict):
            drive_id = str(value.get("drive_id", "")).strip()
            index_link = str(value.get("index_link", "")).strip()
        else:
            drive_id, _, index_link = str(value).partition("|")
            drive_id = drive_id.strip()
            index_link = index_link.strip()
        if drive_id:
            normalized[str(name)] = {
                "drive_id": drive_id,
                "index_link": index_link,
            }
    return normalized


def arg_parser(items, arg_base):
    if not items:
        return arg_base
    bool_arg_set = {
        "-b",
        "-bulk",
        "-j",
        "-join",
    }
    t = len(items)
    i = 0
    arg_start = -1

    while i + 1 <= t:
        part = items[i].strip()
        if part in arg_base:
            if arg_start == -1:
                arg_start = i
            if i + 1 == t and part in bool_arg_set or part in ["-j", "-join"]:
                arg_base[part] = True
            else:
                sub_list = []
                for j in range(i + 1, t):
                    item = items[j].strip()
                    if item in arg_base:
                        if part in bool_arg_set and not sub_list:
                            arg_base[part] = True
                        break
                    sub_list.append(item.strip())
                    i += 1
                if sub_list:
                    arg_base[part] = " ".join(sub_list)
        i += 1

    link = []
    if items[0].strip() not in arg_base:
        if arg_start == -1:
            link.extend(item.strip() for item in items)
        else:
            link.extend(items[r].strip() for r in range(arg_start))
        if link:
            arg_base["link"] = " ".join(link)
    return arg_base


# ============================================================================
# 8. TELEGRAM MESSAGE UTILITIES & RESTRICTED LINK RESOLVER
# ============================================================================


async def sendMessage(message, text, buttons=None, photo=None, **kwargs):
    try:
        if isinstance(text, str):
            text = strip_html_custom_emojis(text)
        if photo:
            try:
                if photo == "IMAGES":
                    if config_dict.get("START_IMAGES"):
                        photo = choice(config_dict["START_IMAGES"])
                    else:
                        photo = None
                if photo:
                    return await message.reply_photo(
                        photo=photo,
                        reply_to_message_id=message.id,
                        caption=text,
                        reply_markup=buttons,
                        disable_notification=True,
                        **kwargs,
                    )
            except Exception as e:
                LOGGER.error(format_exc())
        return await message.reply(
            text=text,
            quote=True,
            disable_web_page_preview=True,
            disable_notification=True,
            reply_markup=buttons,
            **kwargs,
        )
    except FloodWait as f:
        LOGGER.warning(str(f))
        await sleep(f.value * 1.2)
        return await sendMessage(message, text, buttons, photo, **kwargs)
    except ReplyMarkupInvalid:
        return await sendMessage(message, text, None, photo, **kwargs)
    except MessageEmpty:
        return await sendMessage(message, text, parse_mode=None)
    except Exception as e:
        LOGGER.error(format_exc())
        return str(e)


async def sendCustomMsg(chat_id, text, buttons=None, photo=None, debug=False):
    try:
        if isinstance(text, str):
            text = strip_html_custom_emojis(text)
        if photo:
            try:
                if photo == "IMAGES":
                    if config_dict.get("START_IMAGES"):
                        photo = choice(config_dict["START_IMAGES"])
                    else:
                        photo = None
                if photo:
                    return await bot.send_photo(
                        chat_id=chat_id,
                        photo=photo,
                        caption=text,
                        reply_markup=buttons,
                        disable_notification=True,
                    )
            except IndexError:
                pass
            except Exception:
                LOGGER.error(format_exc())
        return await bot.send_message(
            chat_id=chat_id,
            text=text,
            disable_web_page_preview=True,
            disable_notification=True,
            reply_markup=buttons,
        )
    except FloodWait as f:
        LOGGER.warning(str(f))
        await sleep(f.value * 1.2)
        return await sendCustomMsg(chat_id, text, buttons, photo)
    except ReplyMarkupInvalid:
        return await sendCustomMsg(chat_id, text, None, photo)
    except Exception as e:
        if debug:
            raise e
        LOGGER.error(format_exc())
        return str(e)


async def chat_info(channel_id):
    raw_id = str(channel_id or "").strip()
    if not raw_id:
        return None
    # Strip topic suffix if present (e.g. -100123456:12)
    if ":" in raw_id and not raw_id.startswith("http"):
        raw_id = raw_id.split(":", 1)[0].strip()
    if raw_id.startswith(("https://t.me/", "http://t.me/", "t.me/")):
        slug = raw_id.split("t.me/", 1)[1].strip("/").split("/")[0]
        if slug and not slug.startswith("+"):
            raw_id = f"@{slug}"

    candidates = []
    if raw_id.startswith("-100") and raw_id[1:].isdigit():
        candidates.append(int(raw_id))
    elif raw_id.startswith("-") and raw_id[1:].isdigit():
        candidates.append(int(raw_id))
    elif raw_id.isdigit():
        candidates.append(int(f"-100{raw_id}"))
        candidates.append(int(raw_id))
    elif raw_id.startswith("@"):
        candidates.append(raw_id.lstrip("@"))
    else:
        candidates.append(raw_id)

    for target in candidates:
        try:
            return await bot.get_chat(target)
        except (PeerIdInvalid, ChannelInvalid):
            continue
        except Exception as e:
            LOGGER.error(f"chat_info error for {target}: {e}")
            continue
    LOGGER.error(f"PeerIdInvalid / ChannelInvalid: Could not resolve chat {channel_id}")
    return None


async def get_unjoined_fsub_channels(user_id: int):
    """
    Checks all configured FORCE_SUB_CHANNELS for `user_id`.
    Returns a list of (title, invite_url) tuples for channels the user has NOT joined.
    """
    if not user_id:
        return []
    if user_id == OWNER_ID or user_data.get(user_id, {}).get("is_sudo"):
        return []

    raw_ids = str(config_dict.get("FORCE_SUB_CHANNELS", "") or "").strip()
    if not raw_ids:
        return []

    unjoined = []
    tokens = [t.strip() for t in re_split(r"[\s,]+", raw_ids) if t.strip()]
    for token in tokens:
        chat = await chat_info(token)
        if not chat:
            continue
        is_member = False
        try:
            member = await bot.get_chat_member(chat.id, user_id)
            status = getattr(member, "status", None)
            if status in (ChatMemberStatus.LEFT, ChatMemberStatus.BANNED):
                is_member = False
            elif status == ChatMemberStatus.RESTRICTED and getattr(member, "is_member", True) is False:
                is_member = False
            else:
                is_member = True
        except UserNotParticipant:
            is_member = False
        except RPCError as e:
            LOGGER.warning(f"ForceSub check RPC warning for {token}: {e}")
            is_member = True
        except Exception as e:
            LOGGER.warning(f"ForceSub check error for {token}: {e}")
            is_member = True

        if not is_member:
            invite_url = None
            if getattr(chat, "username", None):
                invite_url = f"https://t.me/{chat.username}"
            elif getattr(chat, "invite_link", None):
                invite_url = chat.invite_link
            else:
                try:
                    invite_url = await bot.export_chat_invite_link(chat.id)
                except Exception:
                    pass
            if invite_url:
                unjoined.append((chat.title or "Official Channel", invite_url))
    return unjoined


def build_fsub_Gate_view(user_obj, unjoined_channels, action="start"):
    uid = getattr(user_obj, "id", 0) if user_obj else 0
    u_mention = safe_user_mention(user_obj) or f"<code>{uid}</code>"
    buttons = ButtonMaker()
    for idx, (ch_title, ch_url) in enumerate(unjoined_channels, start=1):
        btn_label = (
            f"📢 𝐉ᴏɪɴ {ch_title}"
            if len(unjoined_channels) == 1
            else f"📢 𝐉ᴏɪɴ {idx}. {ch_title}"
        )
        buttons.ubutton(btn_label, ch_url, position="header")

    buttons.ibutton(
        "✅ 𝐕ᴇʀɪғʏ / 𝐈 𝐇ᴀᴠᴇ 𝐉ᴏɪɴᴇᴅ",
        f"fsub_verify {uid} {action}",
        position="footer",
    )
    msg = (
        "🔒 <b><u>𝐅ᴏʀᴄᴇ 𝐒ᴜʙsᴄʀɪʙᴇ 𝐕ᴇʀɪғɪᴄᴀᴛɪᴏɴ 𝐑ᴇǫᴜɪʀᴇᴅ!</u></b>\n\n"
        f"👋 <b>Hello {u_mention}!</b>\n"
        "⚠️ <i>To use this bot and access all commands & features, you must be a member of our official update channel(s) below.</i>\n\n"
        "📌 <b><u>How to Unlock the Bot :</u></b>\n"
        "1️⃣ Click the <b>📢 Join Channel</b> button(s) below and join.\n"
        "2️⃣ After joining, click <b>✅ Verify / I Have Joined</b> to unlock your menu immediately!"
    )
    h_cols = 1 if len(unjoined_channels) <= 2 else 2
    return msg, buttons.build_menu(h_cols=h_cols, f_cols=1)


async def enforce_force_sub(client, event, action="start"):
    """
    Universal Force Subscribe guard for both Message and CallbackQuery handlers.
    Returns True if user has joined all FORCE_SUB_CHANNELS, False if blocked & prompted.
    """
    is_callback = hasattr(event, "data") and hasattr(event, "message")
    user_obj = getattr(event, "from_user", None) or getattr(event, "sender_chat", None)
    if not user_obj and is_callback and event.message:
        user_obj = getattr(event.message, "from_user", None)
    user_id = getattr(user_obj, "id", 0) if user_obj else 0

    unjoined = await get_unjoined_fsub_channels(user_id)
    if not unjoined:
        return True

    msg, markup = build_fsub_Gate_view(user_obj, unjoined, action=action)
    if is_callback:
        try:
            await event.answer(
                "🔒 Please join our required channel(s) first and click Verify!",
                show_alert=True,
            )
        except Exception:
            pass
        await editMessage(event.message, msg, markup)
    else:
        await sendMessage(event, msg, markup, photo="IMAGES")
    return False


async def sendMultiMessage(chat_ids, text, buttons=None, photo=None):
    msg_dict = {}
    for channel_id in chat_ids.split():
        channel_id, *topic_id = channel_id.split(":")
        topic_id = int(topic_id[0]) if len(topic_id) else None
        chat = await chat_info(channel_id)
        if not chat:
            continue
        try:
            if isinstance(text, str):
                text = strip_html_custom_emojis(text)
            if photo:
                try:
                    if photo == "IMAGES":
                        if config_dict.get("START_IMAGES"):
                            photo = choice(config_dict["START_IMAGES"])
                        else:
                            photo = None
                    if photo:
                        sent = await bot.send_photo(
                            chat_id=chat.id,
                            photo=photo,
                            caption=text,
                            reply_to_message_id=topic_id,
                            reply_markup=buttons,
                            disable_notification=True,
                        )
                        msg_dict[f"{chat.id}:{topic_id}"] = sent
                        continue
                except IndexError:
                    pass
                except Exception:
                    LOGGER.error(format_exc())
            sent = await bot.send_message(
                chat_id=chat.id,
                text=text,
                reply_to_message_id=topic_id,
                disable_web_page_preview=True,
                disable_notification=True,
                reply_markup=buttons,
            )
            msg_dict[f"{chat.id}:{topic_id}"] = sent
        except FloodWait as f:
            LOGGER.warning(str(f))
            await sleep(f.value * 1.2)
            return await sendMultiMessage(chat_ids, text, buttons, photo)
        except Exception as e:
            LOGGER.error(format_exc())
            return str(e)
    return msg_dict


async def editMessage(message, text, buttons=None, photo=None):
    try:
        if isinstance(text, str):
            text = strip_html_custom_emojis(text)
        if message.media:
            if photo:
                photo = (
                    choice(config_dict["START_IMAGES"])
                    if photo == "IMAGES" and config_dict.get("START_IMAGES")
                    else photo
                )
                if photo and photo != "IMAGES":
                    return await message.edit_media(
                        InputMediaPhoto(photo, text), reply_markup=buttons
                    )
            return await message.edit_caption(caption=text, reply_markup=buttons)
        await message.edit(
            text=text,
            disable_web_page_preview=True,
            reply_markup=buttons,
        )
    except FloodWait as f:
        LOGGER.warning(str(f))
        await sleep(f.value * 1.2)
        return await editMessage(message, text, buttons, photo)
    except (MessageNotModified, MessageEmpty):
        pass
    except ReplyMarkupInvalid:
        return await editMessage(message, text, None, photo)
    except Exception as e:
        LOGGER.error(format_exc())
        return str(e)


async def editReplyMarkup(message, reply_markup):
    try:
        return await message.edit_reply_markup(reply_markup=reply_markup)
    except MessageNotModified:
        pass
    except Exception as e:
        LOGGER.error(format_exc())
        return str(e)


async def sendFile(message, file, caption=None, buttons=None):
    try:
        if isinstance(caption, str):
            caption = strip_html_custom_emojis(caption)
        return await message.reply_document(
            document=file,
            quote=True,
            caption=caption,
            disable_notification=True,
            reply_markup=buttons,
        )
    except FloodWait as f:
        LOGGER.warning(str(f))
        await sleep(f.value * 1.2)
        return await sendFile(message, file, caption, buttons)
    except Exception as e:
        LOGGER.error(format_exc())
        return str(e)


async def deleteMessage(message):
    try:
        if message:
            await message.delete()
    except Exception:
        pass


async def auto_delete_message(cmd_message=None, bot_message=None):
    duration = int(config_dict.get("AUTO_DELETE_SECONDS", 60))
    if duration != -1:
        await sleep(duration)
        await deleteMessage(cmd_message)
        await deleteMessage(bot_message)


async def delete_all_messages():
    async with status_reply_dict_lock:
        for key, data in list(status_reply_dict.items()):
            try:
                del status_reply_dict[key]
                await deleteMessage(data[0])
            except Exception as e:
                LOGGER.error(str(e))


async def update_all_messages(force=False):
    async with status_reply_dict_lock:
        if (
            not status_reply_dict
            or not Interval
            or (not force and time() - list(status_reply_dict.values())[0][1] < 3)
        ):
            return
        for chat_id in list(status_reply_dict.keys()):
            status_reply_dict[chat_id][1] = time()
    async with status_reply_dict_lock:
        for chat_id in list(status_reply_dict.keys()):
            entry = status_reply_dict.get(chat_id)
            if not entry:
                continue
            is_user = chat_id > 0
            cur_msg, cur_buttons = await get_readable_message(
                chat_id if is_user else 0,
                is_user,
                entry[2],
                entry[3],
            )
            if cur_msg is None:
                continue
            if cur_msg != getattr(entry[0], "text", None):
                rcode = await editMessage(
                    entry[0],
                    cur_msg,
                    cur_buttons,
                )
                if isinstance(rcode, str) and rcode.startswith("Telegram says: [400"):
                    del status_reply_dict[chat_id]
                    continue
                entry[0].text = cur_msg
                entry[1] = time()


async def sendStatusMessage(msg):
    progress, buttons = await get_readable_message(
        msg.from_user.id if msg.chat.type == ChatType.PRIVATE else 0,
        msg.chat.type == ChatType.PRIVATE,
    )
    if progress is None:
        return
    async with status_reply_dict_lock:
        chat_id = msg.chat.id
        if chat_id in list(status_reply_dict.keys()):
            message = status_reply_dict[chat_id][0]
            await deleteMessage(message)
            del status_reply_dict[chat_id]
        message = await sendMessage(msg, progress, buttons)
        if hasattr(message, "text"):
            message.text = progress
            status_reply_dict[chat_id] = [message, time(), 1, "All"]
            if not Interval:
                Interval.append(
                    setInterval(
                        config_dict["STATUS_UPDATE_INTERVAL"], update_all_messages
                    )
                )


async def open_category_btns(message):
    user_id = message.from_user.id
    msg_id = message.id
    buttons = ButtonMaker()
    user_tds = await fetch_user_drive_categories(user_id)
    all_cats = {**categories_dict, **user_tds}
    for _name in all_cats.keys():
        buttons.ibutton(f"📁 {_name}", f"scat {user_id} {msg_id} {_name.replace(' ', '_')}")
    buttons.ibutton("❌ Cancel", f"scat {user_id} {msg_id} scancel", "footer")
    prompt = await sendMessage(
        message,
        "<b>🗂️ Please Choose a Google Drive Category:</b>\n<i>⏱ Timeout: 60s</i>",
        buttons.build_menu(2),
    )
    bot_cache[msg_id] = [None, None, False, False]
    start_time = time()
    while time() - start_time <= 60:
        await sleep(0.5)
        if bot_cache[msg_id][2] or bot_cache[msg_id][3]:
            break
    drive_id, index_link, _, is_cancelled = bot_cache.pop(msg_id, [None, None, False, True])
    await deleteMessage(prompt)
    return drive_id, index_link, is_cancelled


async def select_category(_, query):
    user_id = query.from_user.id
    data = query.data.split()
    msg_id = int(data[2])
    if user_id != int(data[1]):
        return await query.answer("Not Yours!", show_alert=True)
    if msg_id not in bot_cache:
        return await query.answer("Old Task!", show_alert=True)
    if data[3] == "scancel":
        await query.answer("Cancelled!")
        bot_cache[msg_id][3] = True
        return
    await query.answer()
    cat_name = data[3].replace("_", " ")
    user_tds = await fetch_user_drive_categories(user_id)
    all_cats = {**categories_dict, **user_tds}
    cat_info = next(
        (v for k, v in all_cats.items() if k.casefold() == cat_name.casefold()),
        {},
    )
    bot_cache[msg_id][0] = cat_info.get("drive_id")
    bot_cache[msg_id][1] = cat_info.get("index_link")
    bot_cache[msg_id][2] = True


async def open_dump_btns(message):
    user_id = message.from_user.id
    msg_id = message.id
    buttons = ButtonMaker()
    user_dumps = await fetch_user_dumps(user_id)
    for _name in user_dumps.keys():
        buttons.ibutton(f"📢 {_name}", f"udmp {user_id} {msg_id} {_name.replace(' ', '_')}")
    buttons.ibutton("📢 All Dumps", f"udmp {user_id} {msg_id} All", "header")
    buttons.ibutton("❌ Cancel", f"udmp {user_id} {msg_id} ucancel", "footer")
    prompt = await sendMessage(
        message,
        "<b>📢 Please Choose a Dump Channel:</b>\n<i>⏱ Timeout: 60s</i>",
        buttons.build_menu(2),
    )
    bot_cache[msg_id] = [None, False, False]
    start_time = time()
    while time() - start_time <= 60:
        await sleep(0.5)
        if bot_cache[msg_id][1] or bot_cache[msg_id][2]:
            break
    dump_id, _, is_cancelled = bot_cache.pop(msg_id, [None, False, True])
    await deleteMessage(prompt)
    return dump_id, is_cancelled


async def select_dump(_, query):
    user_id = query.from_user.id
    data = query.data.split()
    msg_id = int(data[2])
    if user_id != int(data[1]):
        return await query.answer("Not Yours!", show_alert=True)
    if msg_id not in bot_cache:
        return await query.answer("Old Task!", show_alert=True)
    if data[3] == "ucancel":
        await query.answer("Cancelled!")
        bot_cache[msg_id][2] = True
        return
    await query.answer()
    dump_name = data[3].replace("_", " ")
    user_dumps = await fetch_user_dumps(user_id)
    if dump_name == "All":
        bot_cache[msg_id][0] = list(user_dumps.values())
    else:
        bot_cache[msg_id][0] = user_dumps.get(dump_name)
    bot_cache[msg_id][1] = True


bot.add_handler(CallbackQueryHandler(select_category, filters=create(lambda _, __, q: q.data and q.data.startswith("scat"))))
bot.add_handler(CallbackQueryHandler(select_dump, filters=create(lambda _, __, q: q.data and q.data.startswith("udmp"))))


async def get_tg_link_content(link, user_id, decrypter=None):
    message = None
    if link.startswith("https://t.me/"):
        private = False
        msg = re_match(
            r"https:\/\/t\.me\/(?:c\/)?([^\/]+)\/([0-9]+)(?:\/([0-9]+))?",
            link.strip(),
        )
        if not msg:
            raise ValueError("Invalid Telegram message link!")
        chat = msg.group(1)
        msg_id = int(msg.group(3) or msg.group(2))
        user_dict = user_data.get(user_id, {})

        if chat.isdigit():
            chat = int(f"-100{chat}")
            private = True

        # 1. Try Bot Client first (works for public channels & private channels where Bot is Admin)
        try:
            message = await bot.get_messages(chat_id=chat, message_ids=msg_id)
            if message and not getattr(message, "empty", False):
                return message, "bot"
        except Exception:
            message = None

        # 2. Try Owner/Global User Session (`bot_state.user`) if available
        if bot_state.USER_SESSION_READY and bot_state.user:
            try:
                u_msg = await bot_state.user.get_messages(chat_id=chat, message_ids=msg_id)
                if u_msg and not getattr(u_msg, "empty", False):
                    return u_msg, "user"
            except Exception:
                pass

        # 3. Try User's Personal Session String (`usess` in `/usetting`)
        stored_sess = user_dict.get("usess") or user_dict.get("user_string") or ""
        if stored_sess:
            from admin_vip import clean_session_string

            raw_sess = ""
            cleaned_stored = clean_session_string(stored_sess) if isinstance(stored_sess, str) else ""
            if cleaned_stored and len(cleaned_stored) > 100 and not cleaned_stored.startswith("gAAAAA"):
                raw_sess = cleaned_stored
            elif decrypter is not None:
                try:
                    raw_sess = clean_session_string(
                        decrypter.decrypt(
                            cleaned_stored.encode() if cleaned_stored else (stored_sess.encode() if isinstance(stored_sess, str) else stored_sess)
                        ).decode()
                    )
                except Exception as e:
                    raise ValueError(f"Wrong decryption key or invalid User Session: {e}")
            else:
                return None, ""

            if raw_sess:
                try:
                    async with Client(
                        name=f"usess_{user_id}",
                        api_id=API_ID,
                        api_hash=API_HASH,
                        session_string=raw_sess,
                        in_memory=True,
                        no_updates=True,
                    ) as u_client:
                        u_msg = await u_client.get_messages(chat_id=chat, message_ids=msg_id)
                        if u_msg and not getattr(u_msg, "empty", False):
                            bin_ch = config_dict.get("LOG_CHANNEL") or LOG_CHANNEL
                            if bin_ch:
                                try:
                                    bin_id = int(str(bin_ch).split()[0].split(":")[0])
                                    copied = await u_client.copy_message(
                                        chat_id=bin_id,
                                        from_chat_id=chat,
                                        message_id=msg_id,
                                        disable_notification=True,
                                    )
                                    b_msg = await bot.get_messages(chat_id=bin_id, message_ids=copied.id)
                                    if b_msg and not getattr(b_msg, "empty", False):
                                        setattr(b_msg, "_bin_cleanup_id", copied.id)
                                        return b_msg, "bot"
                                except Exception:
                                    pass
                            setattr(u_msg, "_raw_usess", raw_sess)
                            return u_msg, "user_sess"
                except Exception as e:
                    raise ValueError(
                        f"Your User Session cannot access this chat/post ({e}). Make sure your account has joined the channel!"
                    )

        if private:
            raise ValueError(
                "🔒 <b>Private Channel Detected!</b>\n"
                "Please add your <b>User Session String</b> in <code>/usetting</code> (or generate one via <code>/gensession</code>) to save from private channels where the bot is not an admin."
            )
        raise ValueError("Message not found or inaccessible! Check the link and try again.")
    raise ValueError("Invalid Telegram link format!")


# ============================================================================
# 9. TASK MANAGER, QUEUE & QUOTA CHECKS
# ============================================================================


async def stop_duplicate_check(name, listener):
    user_dict = user_data.get(listener.message.from_user.id, {})
    if (
        not user_dict.get("STOP_DUPLICATE", False)
        or listener.isLeech
        or listener.upPath != "gd"
    ):
        return False, None
    from uploader import GoogleDriveHelper

    LOGGER.info(f"Checking File/Folder if already in Drive: {name}")
    var, _ = await sync_to_async(
        GoogleDriveHelper(user_id=listener.message.from_user.id).drive_list,
        name,
        True,
        True,
        userId=listener.message.from_user.id,
    )
    if var:
        return "File/Folder is already available in Google Drive!", None
    return False, None


async def timeval_check(user_id):
    from admin_vip import is_owner_or_sudo, is_premium_user

    if is_owner_or_sudo(user_id) or is_premium_user(user_id):
        return 0
    wait_interval = int(config_dict.get("FREE_USER_COOLDOWN") or 60)
    if wait_interval <= 0:
        return 0
    last_time = bot_cache.get("user_last_task_time", {}).get(user_id, 0)
    elapsed = time() - last_time
    if elapsed < wait_interval:
        return int(wait_interval - elapsed)
    return 0


def format_task_errors(tag, error_msg, mode="#Save | #Restricted"):
    errors_str = "\n".join(f"• {e}" for e in error_msg)
    return BotTheme("STOP_BOT", u_men=tag, mode=mode, error=errors_str)


async def limit_checker(size, listener):
    from admin_vip import is_owner_or_sudo, is_premium_user

    LOGGER.info("Checking Size Limit of task")
    user_id = listener.message.from_user.id
    if is_owner_or_sudo(user_id):
        return
    is_vip = is_premium_user(user_id)
    limit_exceeded = ""
    if listener.isLeech:
        if not is_vip and size > 2 * 1024 * 1024 * 1024:
            limit_exceeded = (
                f"👑 <b>Free User Limit is 2 GB!</b>\n"
                f"📦 <b>Your File Size:</b> <code>{get_readable_file_size(size)}</code>\n"
                f"💎 <i>Upgrade to VIP Premium to save files up to 4 GB!</i>"
            )
        elif is_vip and size > 4 * 1024 * 1024 * 1024:
            limit_exceeded = (
                f"⚠️ <b>Telegram Maximum File Limit is 4 GB!</b>\n"
                f"📦 <b>Your File Size:</b> <code>{get_readable_file_size(size)}</code>"
            )
    if limit_exceeded:
        return f"{limit_exceeded}.\nYour File/Folder size is {get_readable_file_size(size)}."


async def task_utils(message):
    from admin_vip import is_owner_or_sudo, is_premium_user

    LOGGER.info("Running Task Manager Checks ...")
    msg = []
    button = None
    user_id = message.from_user.id
    is_privileged = is_owner_or_sudo(user_id)
    is_vip = is_privileged or is_premium_user(user_id)

    # Enforce Force Subscribe across BOTH Private Chat and Groups
    unjoined_fsub = await get_unjoined_fsub_channels(user_id)
    if unjoined_fsub:
        if button is None:
            button = ButtonMaker()
        for idx, (ch_title, ch_url) in enumerate(unjoined_fsub, start=1):
            button.ubutton(f"📢 𝐉ᴏɪɴ {ch_title}", ch_url, "header")
            msg.append(
                f"🔒 Please join <b>{escape(ch_title)}</b> to use this bot."
            )
        button.ibutton(
            "✅ 𝐕ᴇʀɪғʏ / 𝐈 𝐇ᴀᴠᴇ 𝐉ᴏɪɴᴇᴅ",
            f"fsub_verify {user_id} start",
            "footer",
        )

    if message.chat.type != ChatType.PRIVATE:
        if config_dict.get("SEND_TO_PM", True) or user_data.get(user_id, {}).get("bot_pm", False):
            try:
                await bot.get_users(user_id)
            except Exception:
                pass

    if not is_privileged:
        if not is_vip:
            active_user_tasks = await getAllDownload("all", user_id)
            if len(active_user_tasks) >= 1:
                msg.append(
                    "🆓 <b>Free Plan Limit:</b> Only <b>1 task at a time</b> is allowed! Wait for your current task to complete or upgrade to VIP."
                )
            wait_sec = await timeval_check(user_id)
            if wait_sec:
                msg.append(
                    f"⏳ <b>Free User Cooldown:</b> Please wait <code>{wait_sec}s</code> before starting your next task."
                )
        else:
            if USER_MAX_TASKS := config_dict["USER_MAX_TASKS"]:
                active_user_tasks = await getAllDownload("all", user_id)
                if len(active_user_tasks) >= USER_MAX_TASKS:
                    msg.append(
                        f"Your max concurrent tasks limit ({USER_MAX_TASKS}) has been reached."
                    )
        if BOT_MAX_TASKS := config_dict["BOT_MAX_TASKS"]:
            all_tasks = await getAllDownload("all")
            if len(all_tasks) >= BOT_MAX_TASKS:
                msg.append(
                    f"Bot max tasks limit ({BOT_MAX_TASKS}) reached. Please try again shortly."
                )

    if not msg and not is_vip:
        bot_cache.setdefault("user_last_task_time", {})[user_id] = time()

    return msg, button
