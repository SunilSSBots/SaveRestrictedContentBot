#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

import asyncio as _asyncio

try:
    from uvloop import install

    install()
except Exception:
    pass

try:
    _asyncio.get_event_loop()
except RuntimeError:
    _asyncio.set_event_loop(_asyncio.new_event_loop())

from asyncio import Lock
from datetime import datetime
from inspect import signature
from logging import (
    ERROR,
    INFO,
    FileHandler,
    Filter,
    Formatter,
    LogRecord,
    StreamHandler,
    basicConfig,
    getLogger,
)
from os import environ, path as ospath
from time import time

from dotenv import dotenv_values, load_dotenv
from pymongo import MongoClient
from pyrogram import Client, enums
import pyrogram.utils as pyroutils
from pytz import timezone

pyroutils.MIN_CHAT_ID = -999999999999
pyroutils.MIN_CHANNEL_ID = -100999999999999

for _noisy_logger in (
    "urllib3",
    "pyrogram",
    "wzgram",
    "httpx",
    "pymongo",
):
    getLogger(_noisy_logger).setLevel(ERROR)

botStartTime = time()

load_dotenv("config.env", override=False)


class ISTFormatter(Formatter):
    def formatTime(self, record: LogRecord, datefmt: str | None = None) -> str:
        dt: datetime = datetime.fromtimestamp(
            record.created, tz=timezone("Asia/Kolkata")
        )
        return dt.strftime(datefmt or "%d-%b-%y %I:%M:%S %p")


class UnkeptFilter(Filter):
    def filter(self, record: LogRecord) -> bool:
        msg_l = record.getMessage().lower()
        return "unkept" not in msg_l and "warpcrypto" not in msg_l


log_format = "[%(asctime)s] [SS-Bot] [%(levelname)s] ▸ %(message)s"
formatter = ISTFormatter(log_format)

file_handler = FileHandler("log.txt", mode="a")
file_handler.setFormatter(formatter)
file_handler.addFilter(UnkeptFilter())

stream_handler = StreamHandler()
stream_handler.setFormatter(formatter)
stream_handler.addFilter(UnkeptFilter())

basicConfig(handlers=[file_handler, stream_handler], level=INFO)

LOGGER = getLogger(__name__)

Interval = []
user_data = {}
list_drives_dict = {}
categories_dict = {}

download_dict_lock = Lock()
status_reply_dict_lock = Lock()
status_reply_dict = {}
download_dict = {}
bot_cache = {}

ALLOWED_CONFIG_KEYS = {
    "API_ID",
    "API_HASH",
    "AUTHORIZED_CHATS",
    "AUTO_DELETE_SECONDS",
    "BANNED_KEYWORDS",
    "BLACKLIST_USERS",
    "BLOCK_ILLEGAL_CONTENT",
    "BOT_MAX_TASKS",
    "BOT_TOKEN",
    "CAPTION_FONT",
    "DATABASE_URL",
    "FAST_DOWNLOAD",
    "FORCE_SUB_CHANNELS",
    "FREE_DAILY_LIMIT",
    "FREE_USER_COOLDOWN",
    "GDRIVE_FOLDER_ID",
    "GDRIVE_INDEX_URL",
    "HELPER_BOT_TOKENS",
    "LOG_CHANNEL",
    "OWNER_ID",
    "OWNER_USERNAME",
    "PREMIUM_MODE",
    "SEND_TO_PM",
    "SMART_VIDEO_SPLIT",
    "START_IMAGES",
    "STATUS_LIMIT",
    "STATUS_UPDATE_INTERVAL",
    "SUDO_USERS",
    "UPLOAD_AS_DOC",
    "USER_MAX_TASKS",
    "USER_SESSION_STRING",
}


def _build_pyro_client_kwargs(**kwargs):
    try:
        supported = set(signature(Client.__init__).parameters)
    except (TypeError, ValueError):
        return kwargs
    return {key: value for key, value in kwargs.items() if key in supported}


def _env_str(*keys: str, default: str = "") -> str:
    for key in keys:
        val = environ.get(key, "").strip().strip('"').strip("'")
        if val:
            return val
    return default


def _env_bool(*keys: str, default: bool = False) -> bool:
    for key in keys:
        val = environ.get(key, "").strip().strip('"').strip("'").lower()
        if val:
            return val in ("true", "1", "yes", "on")
    return default


def _env_int(*keys: str, default: int | str = ""):
    for key in keys:
        val = environ.get(key, "").strip().strip('"').strip("'")
        if val and val.lstrip("-").isdigit():
            return int(val)
    return default


def _sanitize_mongo_uri(uri: str) -> str:
    uri = (uri or "").strip().strip('"').strip("'")
    if not uri or "?" not in uri:
        return uri
    base, _, query = uri.partition("?")
    valid_pairs = []
    for part in query.replace(";", "&").split("&"):
        part = part.strip()
        if "=" in part:
            k, _, v = part.partition("=")
            k, v = k.strip(), v.strip()
            if k and v:
                valid_pairs.append(f"{k}={v}")
    return f"{base}?{'&'.join(valid_pairs)}" if valid_pairs else base


BOT_TOKEN = _env_str("BOT_TOKEN")
if not BOT_TOKEN:
    LOGGER.error("BOT_TOKEN variable is missing! Exiting now")
    exit(1)

bot_id = BOT_TOKEN.split(":", 1)[0]

DATABASE_URL = _sanitize_mongo_uri(environ.get("DATABASE_URL", ""))
if DATABASE_URL:
    environ["DATABASE_URL"] = DATABASE_URL

config_dict = {}
if DATABASE_URL:
    try:
        conn = MongoClient(DATABASE_URL, serverSelectionTimeoutMS=10000)
        db = conn.saverestrict
        current_config = {
            k: v
            for k, v in dotenv_values("config.env").items()
            if v is not None and str(v).strip() != ""
        }
        old_config = db.settings.deployConfig.find_one({"_id": bot_id})
        if old_config is None:
            if current_config:
                db.settings.deployConfig.replace_one(
                    {"_id": bot_id}, current_config, upsert=True
                )
        else:
            del old_config["_id"]
        if current_config and old_config and old_config != current_config:
            db.settings.deployConfig.replace_one(
                {"_id": bot_id}, current_config, upsert=True
            )
            db.settings.config.update_one(
                {"_id": bot_id}, {"$set": current_config}, upsert=True
            )

        saved_cfg = db.settings.config.find_one({"_id": bot_id})
        if isinstance(old_config, dict):
            for key, value in old_config.items():
                if key == "_id" or value is None or str(value).strip() == "":
                    continue
                if key in ALLOWED_CONFIG_KEYS and not environ.get(key):
                    environ[key] = str(value)

        if isinstance(saved_cfg, dict):
            for key, value in saved_cfg.items():
                if key == "_id" or value is None:
                    continue
                if key in ("BOT_TOKEN", "DATABASE_URL", "API_ID", "API_HASH", "OWNER_ID"):
                    if str(value).strip() and not environ.get(key):
                        environ[key] = str(value).strip()
                    continue
                if key in ALLOWED_CONFIG_KEYS:
                    if isinstance(value, list):
                        environ[key] = " ".join(str(x) for x in value if str(x).strip())
                    else:
                        environ[key] = str(value)

        if pf_dict := db.settings.files.find_one({"_id": bot_id}):
            del pf_dict["_id"]
            for key, value in pf_dict.items():
                if value:
                    with open(key.replace("__", "."), "wb+") as f:
                        f.write(value)
        for drive in db.list_drives[bot_id].find({}):
            key = drive.pop("_id").replace("__", ".")
            list_drives_dict[key] = drive
        for category in db.categories[bot_id].find({}):
            key = category.pop("_id").replace("__", ".")
            categories_dict[key] = category
        conn.close()
        BOT_TOKEN = _env_str("BOT_TOKEN")
        bot_id = BOT_TOKEN.split(":", 1)[0]
        DATABASE_URL = _sanitize_mongo_uri(environ.get("DATABASE_URL", ""))
    except Exception as e:
        LOGGER.error(f"Database initial sync warning: {e}")

OWNER_ID = _env_int("OWNER_ID", default=0)
if not OWNER_ID:
    LOGGER.error("OWNER_ID variable is missing! Exiting now")
    exit(1)

API_ID = _env_int("API_ID", "TELEGRAM_API", default=0)
if not API_ID:
    LOGGER.error("API_ID variable is missing! Exiting now")
    exit(1)

API_HASH = _env_str("API_HASH", "TELEGRAM_HASH")
if not API_HASH:
    LOGGER.error("API_HASH variable is missing! Exiting now")
    exit(1)

OWNER_USERNAME = _env_str("OWNER_USERNAME")
PREMIUM_MODE = _env_bool("PREMIUM_MODE", default=True)
FREE_DAILY_LIMIT = _env_int("FREE_DAILY_LIMIT", "FREE_DAILY_TASK_LIMIT", default=10)

GDRIVE_FOLDER_ID = _env_str("GDRIVE_FOLDER_ID", "GDRIVE_ID")
GDRIVE_INDEX_URL = _env_str("GDRIVE_INDEX_URL", "INDEX_URL").rstrip("/")

DOWNLOAD_DIR = f"{ospath.abspath('.')}/downloads/"
environ["DOWNLOAD_DIR"] = DOWNLOAD_DIR

AUTHORIZED_CHATS = _env_str("AUTHORIZED_CHATS")
for id_ in AUTHORIZED_CHATS.split():
    chat_id, *thread_ids = id_.split(":")
    if chat_id.strip().lstrip("-").isdigit():
        chat_id = int(chat_id.strip())
        user_data.setdefault(chat_id, {})["is_auth"] = True
        if thread_ids:
            user_data[chat_id].setdefault("topic_ids", []).extend(map(int, thread_ids))

SUDO_USERS = _env_str("SUDO_USERS")
for id_ in SUDO_USERS.split():
    if id_.lstrip("-").isdigit():
        user_data.setdefault(int(id_.strip()), {})["is_sudo"] = True

BLACKLIST_USERS = _env_str("BLACKLIST_USERS")
for id_ in BLACKLIST_USERS.split():
    if id_.lstrip("-").isdigit():
        user_data.setdefault(int(id_.strip()), {})["is_blacklist"] = True

_raw_user_sess = _env_str("USER_SESSION_STRING").strip('"').strip("'")
_sess_tokens = [
    p.strip("`'\" \t")
    for ln in _raw_user_sess.splitlines()
    if ln.strip() and not ln.strip().startswith("#")
    for p in ln.replace("<code>", "").replace("</code>", "").split()
    if len(p.strip("`'\" \t")) > 50 and not p.strip().startswith("#")
]
USER_SESSION_STRING = max(_sess_tokens, key=len) if _sess_tokens else _raw_user_sess
if USER_SESSION_STRING:
    LOGGER.info("User Session Client        : Initializing (4GB Mode)...")
    user = Client(
        **_build_pyro_client_kwargs(
            name="user_session",
            api_id=API_ID,
            api_hash=API_HASH,
            session_string=USER_SESSION_STRING,
            parse_mode=enums.ParseMode.HTML,
            in_memory=True,
            no_updates=True,
            sleep_threshold=60,
            max_concurrent_transmissions=100,
            workers=64,
        )
    )
    IS_PREMIUM_USER = True
    MAX_SPLIT_SIZE = 4194304000
else:
    IS_PREMIUM_USER = False
    user = ""
    MAX_SPLIT_SIZE = 2097152000

try:
    import shutil as _shutil

    if not _shutil.which("ffmpeg") or not _shutil.which("ffprobe"):
        import static_ffmpeg

        static_ffmpeg.add_paths()
except Exception:
    pass

USER_SESSION_READY = False
FAST_DOWNLOAD = _env_bool("FAST_DOWNLOAD", "FAST_TG_DOWNLOAD", default=True)

HELPER_BOT_TOKENS = _env_str("HELPER_BOT_TOKENS", "MULTI_BOT_TOKENS")
EXTRA_BOT_CLIENTS = []
for idx, x_token in enumerate(HELPER_BOT_TOKENS.replace(",", " ").split(), start=1):
    x_token = x_token.strip()
    if x_token and ":" in x_token and x_token != BOT_TOKEN:
        try:
            EXTRA_BOT_CLIENTS.append(
                Client(
                    **_build_pyro_client_kwargs(
                        name=f"extra_bot_{idx}",
                        api_id=API_ID,
                        api_hash=API_HASH,
                        bot_token=x_token,
                        no_updates=True,
                        in_memory=True,
                        sleep_threshold=60,
                        max_concurrent_transmissions=100,
                        workers=32,
                    )
                )
            )
        except Exception as e:
            LOGGER.warning(f"Failed to init extra bot client #{idx}: {e}")

raw_log_ch = _env_str("LOG_CHANNEL", "BIN_CHANNEL", "LEECH_LOG_ID")
try:
    LOG_CHANNEL = int(raw_log_ch.split()[0].split(":")[0]) if raw_log_ch else ""
except Exception:
    LOG_CHANNEL = ""

BLOCK_ILLEGAL_CONTENT = _env_bool("BLOCK_ILLEGAL_CONTENT", default=True)
BANNED_KEYWORDS = _env_str("BANNED_KEYWORDS")
STATUS_UPDATE_INTERVAL = _env_int("STATUS_UPDATE_INTERVAL", default=6)
AUTO_DELETE_SECONDS = _env_int(
    "AUTO_DELETE_SECONDS", "AUTO_DELETE_MESSAGE_DURATION", default=60
)
STATUS_LIMIT = _env_int("STATUS_LIMIT", default=5)

UPLOAD_AS_DOC = _env_bool("UPLOAD_AS_DOC", "AS_DOCUMENT", default=False)
SMART_VIDEO_SPLIT = _env_bool("SMART_VIDEO_SPLIT", "MEDIA_SPLIT", default=True)
SEND_TO_PM = _env_bool("SEND_TO_PM", "BOT_PM", default=True)

FORCE_SUB_CHANNELS = _env_str("FORCE_SUB_CHANNELS", "FSUB_IDS")
FREE_USER_COOLDOWN = _env_int("FREE_USER_COOLDOWN", "USER_TIME_INTERVAL", default=60)
USER_MAX_TASKS = _env_int("USER_MAX_TASKS", default=1)
BOT_MAX_TASKS = _env_int("BOT_MAX_TASKS", default=15)

CAPTION_FONT = _env_str("CAPTION_FONT", "CAP_FONT", default="code").lower()
if CAPTION_FONT not in {"", "b", "i", "u", "s", "spoiler", "code"}:
    CAPTION_FONT = "code"

raw_images = _env_str("START_IMAGES", "IMAGES")
START_IMAGES = (
    raw_images.replace("'", "")
    .replace('"', "")
    .replace("[", "")
    .replace("]", "")
    .replace(",", "")
    .split()
    if raw_images
    else []
)

config_dict = {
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
    "DATABASE_URL": DATABASE_URL,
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
    "STATUS_UPDATE_INTERVAL": STATUS_UPDATE_INTERVAL,
    "SUDO_USERS": SUDO_USERS,
    "UPLOAD_AS_DOC": UPLOAD_AS_DOC,
    "USER_MAX_TASKS": USER_MAX_TASKS,
    "USER_SESSION_STRING": USER_SESSION_STRING,
}

if GDRIVE_FOLDER_ID:
    list_drives_dict["Main"] = {
        "drive_id": GDRIVE_FOLDER_ID,
        "index_link": GDRIVE_INDEX_URL,
    }
    categories_dict["Root"] = {
        "drive_id": GDRIVE_FOLDER_ID,
        "index_link": GDRIVE_INDEX_URL,
    }

LOGGER.info("Primary Bot Client         : Initializing from BOT_TOKEN...")
bot = Client(
    **_build_pyro_client_kwargs(
        name="bot",
        api_id=API_ID,
        api_hash=API_HASH,
        bot_token=BOT_TOKEN,
        parse_mode=enums.ParseMode.HTML,
        sleep_threshold=60,
        max_concurrent_transmissions=100,
        workers=64,
    )
)
bot_name = ""
restart_bot = None
