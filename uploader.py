#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import gather, sleep
from html import escape
from json import dumps as jsondumps
from logging import ERROR, getLogger
from os import listdir, path as ospath, remove as osremove, walk
from pickle import load as pload
from re import match as re_match, search as re_search, sub as re_sub
from time import time
from traceback import format_exc
from urllib.parse import parse_qs, quote as rquote, urlparse

import aiohttp
from aiofiles import open as aio_open
from aiofiles.os import (
    makedirs,
    mkdir,
    path as aiopath,
    remove as aioremove,
    rename as aiorename,
    rmdir,
)
from aioshutil import move
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload
from natsort import natsorted
from PIL import Image
from pyrogram import StopTransmission
from pyrogram.enums import ChatType
from pyrogram.errors import ChannelInvalid, FloodWait, PeerIdInvalid
from pyrogram.types import InputMediaDocument, InputMediaVideo
from tenacity import (
    RetryError,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

import config as bot_state
from config import (
    DOWNLOAD_DIR,
    Interval,
    LOGGER,
    MAX_SPLIT_SIZE,
    bot,
    config_dict,
    download_dict,
    download_dict_lock,
    list_drives_dict,
    user_data,
)
from database import DbManger
from helpers import (
    BotTheme,
    ButtonMaker,
    GdriveStatus,
    SplitStatus,
    TelegramStatus,
    async_to_sync,
    chat_info,
    delete_all_messages,
    deleteMessage,
    download_image_url,
    editReplyMarkup,
    fetch_user_drive_categories,
    get_readable_file_size,
    get_readable_time,
    get_tg_link_content,
    is_telegram_link,
    is_url,
    send_log_channel_msg,
    sendCustomMsg,
    sendMessage,
    sendMultiMessage,
    setInterval,
    safe_msg_link,
    safe_user_mention,
    strip_html_custom_emojis,
    sync_to_async,
    update_all_messages,
    visible_html_len,
)
from media_tools import (
    clean_all,
    clean_download,
    format_filename,
    get_audio_thumb,
    get_document_type,
    get_media_info,
    get_mime_type,
    get_path_size,
    get_video_resolution,
    join_files,
    process_directory_metadata,
    scan_downloaded_path,
    split_file,
    take_ss,
)

getLogger("pyrogram").setLevel(ERROR)
getLogger("googleapiclient.discovery").setLevel(ERROR)


# ============================================================================
# 1. TELEGRAM 4GB UPLOADER (MTPROTO + PREMIUM USER SESSION + COVER PHOTO)
# ============================================================================


def _convert_image_to_jpeg(src_path, dst_path):
    with Image.open(src_path) as img:
        img.convert("RGB").save(dst_path, "JPEG")


class TgUploader:

    def __init__(self, name=None, path=None, listener=None):
        self.name = name
        self.__last_uploaded = 0
        self.__processed_bytes = 0
        self.__listener = listener
        self.__path = path
        self.__start_time = time()
        self.__total_files = 0
        self.__is_cancelled = False
        self.__retry_error = False
        user_obj = listener.message.from_user or listener.message.sender_chat
        uid = user_obj.id if user_obj else listener.message.chat.id
        self.__thumb = f"Thumbnails/{uid}.jpg"
        self.__sent_msg = None
        self.__msgs_dict = {}
        self.__corrupted = 0
        self.__is_corrupted = False
        self.__media_dict = {"videos": {}, "documents": {}}
        self.__last_msg_in_group = False
        self.__prm_media = False
        self.__client = bot
        self.__up_path = ""
        self.__as_doc = False
        self.__media_group = False
        self.__upload_dest = ""
        self.__bot_pm = False
        self.__user_id = uid
        self.__leechmsg = {}
        self.__leech_utils = self.__listener.leech_utils
        self.__current_cover = None
        self.__orig_filename = None

    async def get_custom_thumb(self, thumb):
        if is_telegram_link(thumb):
            try:
                msg, client = await get_tg_link_content(thumb, self.__user_id)
            except Exception as e:
                LOGGER.error(f"Thumb Access Error: {e}")
                return None
            if not msg or not msg.photo:
                LOGGER.error("Thumb TgLink Invalid: Provide Link to Photo Only !")
                return None
            _client = bot if client == "bot" else bot_state.user
            if not _client or isinstance(_client, str):
                LOGGER.error("Thumb Client Unavailable!")
                return None
            photo_dir = await _client.download_media(msg)
        elif is_url(thumb):
            photo_dir = await download_image_url(thumb)
        else:
            LOGGER.error("Custom Thumb Invalid")
            return None
        if photo_dir and await aiopath.exists(photo_dir):
            path = "Thumbnails"
            if not await aiopath.isdir(path):
                await mkdir(path)
            des_dir = ospath.join(path, f"{time()}.jpg")
            await sync_to_async(_convert_image_to_jpeg, photo_dir, des_dir)
            await aioremove(photo_dir)
            return des_dir
        return None

    @staticmethod
    def _serialize_reply_markup(buttons):
        if not buttons:
            return None
        if isinstance(buttons, str):
            return buttons
        if isinstance(buttons, dict):
            return jsondumps(buttons)

        keyboard = getattr(buttons, "inline_keyboard", None)
        if keyboard is None and isinstance(buttons, list):
            keyboard = buttons
        if not keyboard:
            return None

        raw_keyboard = []
        for row in keyboard:
            raw_row = []
            for btn in row:
                if isinstance(btn, dict):
                    raw_row.append(btn)
                    continue
                btn_dict = {"text": str(getattr(btn, "text", "") or "Button")}
                if getattr(btn, "url", None) is not None:
                    btn_dict["url"] = str(btn.url)
                elif getattr(btn, "callback_data", None) is not None:
                    cb = btn.callback_data
                    if isinstance(cb, bytes):
                        cb = cb.decode("utf-8", "ignore")
                    btn_dict["callback_data"] = str(cb)
                elif getattr(btn, "switch_inline_query", None) is not None:
                    btn_dict["switch_inline_query"] = str(btn.switch_inline_query)
                elif getattr(btn, "switch_inline_query_current_chat", None) is not None:
                    btn_dict["switch_inline_query_current_chat"] = str(
                        btn.switch_inline_query_current_chat
                    )
                elif getattr(btn, "web_app", None) is not None:
                    w_url = getattr(btn.web_app, "url", None) or str(btn.web_app)
                    if w_url:
                        btn_dict["web_app"] = {"url": str(w_url)}
                raw_row.append(btn_dict)
            if raw_row:
                raw_keyboard.append(raw_row)

        if raw_keyboard:
            return jsondumps({"inline_keyboard": raw_keyboard})
        return None

    async def __set_video_cover(
        self, video_msg, cover_path, caption=None, caption_entities=None, buttons=None
    ):
        try:
            if not video_msg or not video_msg.video:
                return video_msg

            if not cover_path or not await aiopath.exists(cover_path):
                return video_msg

            bot_token = bot.bot_token if hasattr(bot, "bot_token") else None
            if not bot_token:
                return video_msg

            api_url = f"https://api.telegram.org/bot{bot_token}/editMessageMedia"

            form = aiohttp.FormData()
            form.add_field("chat_id", str(video_msg.chat.id))
            form.add_field("message_id", str(video_msg.id))

            media_json = {
                "type": "video",
                "media": video_msg.video.file_id,
                "supports_streaming": True,
            }

            if caption:
                media_json["caption"] = caption
                if caption_entities:
                    try:
                        media_json["caption_entities"] = [
                            {
                                "type": (
                                    entity.type.name.lower()
                                    if hasattr(entity.type, "name")
                                    else str(entity.type).split(".")[-1].lower()
                                ),
                                "offset": entity.offset,
                                "length": entity.length,
                                **(
                                    {"url": entity.url}
                                    if hasattr(entity, "url") and entity.url
                                    else {}
                                ),
                                **(
                                    {"user": {"id": entity.user.id}}
                                    if hasattr(entity, "user") and entity.user
                                    else {}
                                ),
                                **(
                                    {"language": entity.language}
                                    if hasattr(entity, "language") and entity.language
                                    else {}
                                ),
                                **(
                                    {"custom_emoji_id": str(entity.custom_emoji_id)}
                                    if getattr(entity, "custom_emoji_id", None)
                                    else {}
                                ),
                            }
                            for entity in caption_entities
                        ]
                    except Exception:
                        media_json["caption"] = re_sub(
                            r'<emoji\s+id=["\']?(\d+)["\']?>(.*?)</emoji>',
                            r'<tg-emoji emoji-id="\1">\2</tg-emoji>',
                            caption,
                        )
                        media_json["parse_mode"] = "HTML"
                else:
                    media_json["caption"] = re_sub(
                        r'<emoji\s+id=["\']?(\d+)["\']?>(.*?)</emoji>',
                        r'<tg-emoji emoji-id="\1">\2</tg-emoji>',
                        caption,
                    )
                    media_json["parse_mode"] = "HTML"

            media_json["cover"] = "attach://cover"
            form.add_field("media", jsondumps(media_json))

            async with aio_open(cover_path, "rb") as f:
                cover_data = await f.read()
                form.add_field(
                    "cover",
                    cover_data,
                    filename="cover.jpg",
                    content_type="image/jpeg",
                )

            markup_json = self._serialize_reply_markup(buttons)
            if markup_json:
                form.add_field("reply_markup", markup_json)

            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=30)
            ) as session:
                async with session.post(api_url, data=form) as resp:
                    result = await resp.json()
                    if result.get("ok"):
                        return video_msg
                    desc = str(result.get("description", ""))
                    if "message is not modified" in desc.lower():
                        return video_msg
                    if markup_json:
                        try:
                            retry_form = aiohttp.FormData()
                            retry_form.add_field("chat_id", str(video_msg.chat.id))
                            retry_form.add_field("message_id", str(video_msg.id))
                            retry_form.add_field("media", jsondumps(media_json))
                            async with aio_open(cover_path, "rb") as rf:
                                retry_cover_data = await rf.read()
                                retry_form.add_field(
                                    "cover",
                                    retry_cover_data,
                                    filename="cover.jpg",
                                    content_type="image/jpeg",
                                )
                            async with session.post(
                                api_url, data=retry_form
                            ) as retry_resp:
                                retry_result = await retry_resp.json()
                                if retry_result.get("ok"):
                                    if buttons:
                                        try:
                                            await editReplyMarkup(video_msg, buttons)
                                        except Exception:
                                            pass
                                    return video_msg
                        except Exception:
                            pass
                    return video_msg
        except Exception as e:
            LOGGER.error(f"Error in __set_video_cover: {e}")
            return video_msg

    async def __copy_file(self):
        has_cover = self.__current_cover and await aiopath.exists(self.__current_cover)
        is_video_msg = self.__sent_msg and self.__sent_msg.video

        try:
            target_chat_id = self.__listener.message.chat.id
            if (
                not self.__bot_pm
                and not self.__listener.isPrivate
                and target_chat_id != self.__sent_msg.chat.id
            ):
                reply_id = (
                    self.__listener.message.id
                    if getattr(self.__listener.message.chat, "type", None)
                    != ChatType.CHANNEL
                    else None
                )
                orig_copy = await bot.copy_message(
                    chat_id=target_chat_id,
                    from_chat_id=self.__sent_msg.chat.id,
                    message_id=self.__sent_msg.id,
                    reply_to_message_id=reply_id,
                )
                if orig_copy and is_video_msg and has_cover:
                    await self.__set_video_cover(
                        orig_copy,
                        self.__current_cover,
                        orig_copy.caption,
                        orig_copy.caption_entities,
                        orig_copy.reply_markup,
                    )
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in Original Chat:\n{str(err)}")

        try:
            should_send_pm = self.__listener.isPrivate or (
                self.__bot_pm
                and (bool(self.__leechmsg) or self.__listener.isSuperGroup)
            )
            if should_send_pm and self.__sent_msg.chat.id != self.__user_id:
                reply_to_pm = (
                    self.__listener.botpmmsg.id
                    if self.__listener.botpmmsg
                    else (
                        self.__listener.message.id
                        if self.__listener.isPrivate
                        else None
                    )
                )
                copied = await bot.copy_message(
                    chat_id=self.__user_id,
                    from_chat_id=self.__sent_msg.chat.id,
                    message_id=self.__sent_msg.id,
                    reply_to_message_id=reply_to_pm,
                )

                if copied and is_video_msg and has_cover:
                    await self.__set_video_cover(
                        copied,
                        self.__current_cover,
                        copied.caption,
                        copied.caption_entities,
                        copied.reply_markup,
                    )
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in BotPM:\n{str(err)}")

        try:
            if len(self.__leechmsg) > 1:
                for chat_id, msg in list(self.__leechmsg.items())[1:]:
                    chat_id, *_ = chat_id.split(":")
                    leech_copy = await bot.copy_message(
                        chat_id=int(chat_id),
                        from_chat_id=self.__sent_msg.chat.id,
                        message_id=self.__sent_msg.id,
                        reply_to_message_id=msg.id,
                    )

                    if leech_copy and is_video_msg and has_cover:
                        await self.__set_video_cover(
                            leech_copy,
                            self.__current_cover,
                            leech_copy.caption,
                            leech_copy.caption_entities,
                            leech_copy.reply_markup,
                        )
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in Leech Log:\n{str(err)}")

        try:
            if self.__upload_dest:
                for channel_id in self.__upload_dest:
                    if chat := (await chat_info(channel_id)):
                        try:
                            dump_copy = await bot.copy_message(
                                chat_id=chat.id,
                                from_chat_id=self.__sent_msg.chat.id,
                                message_id=self.__sent_msg.id,
                            )

                            if dump_copy and is_video_msg and has_cover:
                                await self.__set_video_cover(
                                    dump_copy,
                                    self.__current_cover,
                                    dump_copy.caption,
                                    dump_copy.caption_entities,
                                    dump_copy.reply_markup,
                                )
                        except (ChannelInvalid, PeerIdInvalid) as e:
                            LOGGER.error(f"{e.NAME}: {e.MESSAGE} for {channel_id}")
                            continue
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in User Dump:\n{str(err)}")

    async def __upload_progress(self, current, total):
        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
            self.__is_cancelled = True
            try:
                if self.__client:
                    self.__client.stop_transmission()
                if bot_state.user and getattr(bot_state.user, "is_connected", False):
                    bot_state.user.stop_transmission()
                bot.stop_transmission()
            except Exception:
                pass
            raise StopTransmission
        chunk_size = current - self.__last_uploaded
        self.__last_uploaded = current
        self.__processed_bytes += chunk_size

    async def __user_settings(self):
        from admin_vip import is_owner_or_sudo, is_premium_user

        user_dict = user_data.get(self.__user_id, {})
        is_vip = is_owner_or_sudo(self.__user_id) or is_premium_user(self.__user_id)
        self.__as_doc = user_dict.get("as_doc", False) or (
            config_dict.get("UPLOAD_AS_DOC", False) if "as_doc" not in user_dict else False
        )
        self.__media_group = bool(user_dict.get("media_group", False))
        self.__bot_pm = bool(
            user_dict.get("bot_pm", True) or config_dict.get("SEND_TO_PM", True)
        )
        if is_vip:
            ud = self.__listener.upPath
            if not ud and isinstance(user_dict.get("ldump"), dict):
                ud = list(user_dict["ldump"].values())
            self.__upload_dest = (
                ud if ud and isinstance(ud, list) else ([ud] if ud else [])
            )
        else:
            self.__upload_dest = []
        if not await aiopath.exists(self.__thumb):
            attach_p = getattr(self.__listener, "attachment_path", None)
            if is_vip and attach_p and await aiopath.exists(attach_p):
                self.__thumb = attach_p
            else:
                self.__thumb = None

    async def __msg_to_reply(self):
        msg_user = self.__listener.message.from_user
        log_dest = str(config_dict.get("LOG_CHANNEL") or "")
        if log_dest and not self.__listener.excep_chat:
            try:
                self.__leechmsg = await sendMultiMessage(
                    str(log_dest),
                    BotTheme(
                        "L_LOG_START",
                        mention=safe_user_mention(msg_user),
                        uid=msg_user.id if msg_user else 0,
                        msg_link=self.__listener.source_url,
                    ),
                )
            except Exception as er:
                await self.__listener.onUploadError(str(er))
                return False
            if self.__leechmsg:
                self.__sent_msg = list(self.__leechmsg.values())[0]
            else:
                self.__sent_msg = self.__listener.message
        else:
            self.__sent_msg = self.__listener.message
        return True

    async def __prepare_file(self, prefile_, dirpath):
        try:
            file_, cap_mono, display_name = await format_filename(
                prefile_,
                self.__user_id,
                dirpath,
                return_display_name=True,
            )
        except Exception as err:
            LOGGER.info(format_exc())
            return await self.__listener.onUploadError(
                f"Error in Format Filename : {err}"
            )
        if prefile_ != file_:
            new_path = ospath.join(dirpath, file_)
            await aiorename(self.__up_path, new_path)
            self.__up_path = new_path
        if len(file_.encode("utf-8")) > 240:
            if match := re_match(r".+(?=\..+\.0*\d+$)|.+(?=\.part\d+\..+)", file_):
                name = match.group(0)
                ext = file_.split(name, 1)[1]
            elif len(fsplit := ospath.splitext(file_)) > 1:
                name = fsplit[0]
                ext = fsplit[1]
            else:
                name = file_
                ext = ""
            ext_bytes = len(ext.encode("utf-8"))
            remain_bytes = max(32, 240 - ext_bytes)
            while len(name.encode("utf-8")) > remain_bytes and len(name) > 1:
                name = name[:-1]
            name = re_sub(r"[\s._\-]+$", "", name.strip())
            short_name = f"{name}{ext}"
            new_path = ospath.join(dirpath, short_name)
            await aiorename(self.__up_path, new_path)
            self.__up_path = new_path

        if cap_mono:
            if visible_html_len(cap_mono) > 1024:
                cap_mono = strip_html_custom_emojis(cap_mono)
                if len(cap_mono) > 1024:
                    cap_mono = cap_mono[:1021] + "..."

        return cap_mono, file_, display_name

    def __get_input_media(self, subkey, key):
        rlist = []
        for msg in self.__media_dict[key][subkey]:
            if key == "videos":
                input_media = InputMediaVideo(
                    media=msg.video.file_id, caption=msg.caption
                )
            else:
                input_media = InputMediaDocument(
                    media=msg.document.file_id, caption=msg.caption
                )
            rlist.append(input_media)
        return rlist

    async def __switching_client(self):
        LOGGER.info(
            f"Uploading Media by {'Premium User' if self.__prm_media else 'Bot'} Client"
        )
        self.__client = (
            bot_state.user
            if (
                self.__prm_media
                and bot_state.USER_SESSION_READY
                and bot_state.user
            )
            else bot
        )

    async def __send_media_group(self, subkey, key, msgs):
        msgs_list = await msgs[0].reply_to_message.reply_media_group(
            media=self.__get_input_media(subkey, key),
            quote=True,
            disable_notification=True,
        )
        has_cover = self.__current_cover and await aiopath.exists(self.__current_cover)

        if has_cover and key == "videos":
            for msg_item in msgs_list:
                if msg_item.video:
                    await self.__set_video_cover(
                        msg_item, self.__current_cover, msg_item.caption, None
                    )

        for msg in msgs:
            mlink = safe_msg_link(msg)
            if mlink and mlink in self.__msgs_dict:
                del self.__msgs_dict[mlink]
            await deleteMessage(msg)
        del self.__media_dict[key][subkey]
        if self.__listener.isSuperGroup or self.__leechmsg:
            for m in msgs_list:
                mlink = safe_msg_link(m)
                if mlink:
                    self.__msgs_dict[mlink] = m.caption
        self.__sent_msg = msgs_list[-1]

        try:
            target_chat_id = self.__listener.message.chat.id
            if (
                not self.__bot_pm
                and not self.__listener.isPrivate
                and target_chat_id != self.__sent_msg.chat.id
            ):
                await bot.copy_media_group(
                    chat_id=target_chat_id,
                    from_chat_id=self.__sent_msg.chat.id,
                    message_id=self.__sent_msg.id,
                )
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send media group in Original Chat:\n{str(err)}")

        try:
            should_send_pm = self.__listener.isPrivate or (
                self.__bot_pm
                and (
                    (self.__leechmsg and not self.__listener.excep_chat)
                    or self.__listener.isSuperGroup
                )
            )
            if should_send_pm and self.__sent_msg.chat.id != self.__user_id:
                copied_group = await bot.copy_media_group(
                    chat_id=self.__user_id,
                    from_chat_id=self.__sent_msg.chat.id,
                    message_id=self.__sent_msg.id,
                )

                if has_cover and key == "videos" and copied_group:
                    for copied_msg in copied_group:
                        if copied_msg.video:
                            await self.__set_video_cover(
                                copied_msg,
                                self.__current_cover,
                                copied_msg.caption,
                                None,
                            )
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in Bot PM:\n{str(err)}")

        try:
            if self.__upload_dest:
                for channel_id in self.__upload_dest:
                    if dump_chat := (await chat_info(channel_id)):
                        try:
                            dump_group = await bot.copy_media_group(
                                chat_id=dump_chat.id,
                                from_chat_id=self.__sent_msg.chat.id,
                                message_id=self.__sent_msg.id,
                            )

                            if has_cover and key == "videos" and dump_group:
                                for dump_msg in dump_group:
                                    if dump_msg.video:
                                        await self.__set_video_cover(
                                            dump_msg,
                                            self.__current_cover,
                                            dump_msg.caption,
                                            None,
                                        )
                        except (ChannelInvalid, PeerIdInvalid) as e:
                            LOGGER.error(f"{e.NAME}: {e.MESSAGE} for {channel_id}")
                            continue
        except Exception as err:
            if not self.__is_cancelled:
                LOGGER.error(f"Failed To Send in User Dump:\n{str(err)}")

    async def upload(self, size):
        await self.__user_settings()
        res = await self.__msg_to_reply()
        if not res:
            return
        isDeleted = False
        for dirpath, _, files in sorted(await sync_to_async(walk, self.__path)):
            for file_ in natsorted(files):
                self.__up_path = ospath.join(dirpath, file_)
                try:
                    f_size = await aiopath.getsize(self.__up_path)
                    self.__total_files += 1
                    if f_size == 0:
                        LOGGER.error(
                            f"{self.__up_path} size is zero, telegram don't upload zero size files"
                        )
                        self.__corrupted += 1
                        continue
                    if self.__is_cancelled:
                        return
                    can_use_user_client = bool(
                        bot_state.USER_SESSION_READY
                        and bot_state.user
                        and (self.__listener.isSuperGroup or bool(self.__leechmsg))
                    )
                    if (
                        f_size > 2097152000
                        and not can_use_user_client
                        and bot_state.USER_SESSION_READY
                        and bot_state.user
                    ):
                        await self.__listener.onUploadError(
                            "Files over 2GB in Bot PM require LOG_CHANNEL to be configured!"
                        )
                        return
                    # Prefer the Premium user session for every upload when
                    # it is available. Pyrogram selects the account's normal
                    # upload profile internally: Premium user sessions get
                    # the higher profile, while bot sessions use the normal
                    # bot profile. The bot remains the fallback when no user
                    # session is configured.
                    self.__prm_media = can_use_user_client
                    self.__orig_filename = file_
                    cap_mono, file_, display_name = await self.__prepare_file(
                        file_, dirpath
                    )
                    if self.__last_msg_in_group:
                        group_lists = [
                            x for v in self.__media_dict.values() for x in v.keys()
                        ]
                        if (
                            match := re_match(
                                r".+(?=\.0*\d+$)|.+(?=\.part\d+\..+)", self.__up_path
                            )
                        ) and match.group(0) not in group_lists:
                            for key, value in list(self.__media_dict.items()):
                                for subkey, msgs in list(value.items()):
                                    if len(msgs) > 1:
                                        await self.__send_media_group(subkey, key, msgs)
                    self.__last_msg_in_group = False
                    self.__last_uploaded = 0
                    self.__start_time = time()
                    await self.__switching_client()
                    LOGGER.info(
                        "[SSLEECH_UPLOAD_ROUTE] start file=%s size=%.2fMiB "
                        "client=%s premium_media=%s",
                        ospath.basename(self.__up_path),
                        f_size / (1024 * 1024),
                        "user" if self.__client is bot_state.user else "bot",
                        self.__prm_media,
                    )
                    await self.__upload_file(cap_mono, file_)
                    if self.__is_cancelled:
                        return
                    if not self.__is_corrupted and (
                        self.__listener.isSuperGroup or self.__leechmsg
                    ):
                        slink = safe_msg_link(self.__sent_msg)
                        if slink:
                            self.__msgs_dict[slink] = display_name
                    await sleep(0.3)
                except Exception as err:
                    if isinstance(err, RetryError):
                        LOGGER.info(
                            f"Total Attempts: {err.last_attempt.attempt_number}"
                        )
                    else:
                        LOGGER.error(f"{format_exc()}. Path: {self.__up_path}")
                    if self.__is_cancelled:
                        return
                    continue
                finally:
                    if not self.__is_cancelled and await aiopath.exists(self.__up_path):
                        await aioremove(self.__up_path)
        for key, value in list(self.__media_dict.items()):
            for subkey, msgs in list(value.items()):
                if len(msgs) > 1:
                    await self.__send_media_group(subkey, key, msgs)
        if self.__is_cancelled:
            return
        if self.__total_files == 0:
            await self.__listener.onUploadError(
                "No files to upload. In case you have filled EXTENSION_FILTER, then check if all files have those extensions or not."
            )
            return
        if self.__total_files <= self.__corrupted:
            await self.__listener.onUploadError(
                "Files Corrupted or unable to upload. Check logs!"
            )
            return
        if self.__retry_error:
            await self.__listener.onUploadError(
                "Unknown Error Occurred. Check logs & Contact Bot Owner!"
            )
            return
        LOGGER.info(f"Leech Completed: {self.name}")
        await self.__listener.onUploadComplete(
            None,
            size,
            self.__msgs_dict,
            self.__total_files,
            self.__corrupted,
            self.name,
        )

    @retry(
        wait=wait_exponential(multiplier=2, min=4, max=8),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
    )
    async def __upload_file(self, cap_mono, file, force_document=False):
        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
            self.__is_cancelled = True
            return
        if self.__thumb is not None and not await aiopath.exists(self.__thumb):
            self.__thumb = None
        thumb = self.__thumb
        self.__is_corrupted = False
        key = ""
        attempt_base_bytes = self.__processed_bytes
        self.__last_uploaded = 0
        self.__start_time = time()
        try:
            is_video, is_audio, is_image = await get_document_type(self.__up_path)

            if self.__leech_utils["thumb"]:
                thumb = await self.get_custom_thumb(self.__leech_utils["thumb"])

            if not is_image and thumb is None and is_audio and not is_video:
                thumb = await get_audio_thumb(self.__up_path)

            if (
                self.__as_doc
                or force_document
                or (not is_video and not is_audio and not is_image)
            ):
                key = "documents"
                if is_video and thumb is None:
                    thumb = await take_ss(self.__up_path, None)
                self.__current_cover = thumb
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                    self.__is_cancelled = True
                    return
                nrml_media = await self.__client.send_document(
                    chat_id=self.__sent_msg.chat.id,
                    reply_to_message_id=self.__sent_msg.id,
                    document=self.__up_path,
                    thumb=thumb,
                    caption=cap_mono,
                    force_document=True,
                    disable_notification=True,
                    progress=self.__upload_progress,
                )
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False) or not nrml_media:
                    self.__is_cancelled = True
                    return

                if self.__prm_media and not self.__leechmsg:
                    try:
                        self.__sent_msg = await bot.copy_message(
                            nrml_media.chat.id,
                            nrml_media.chat.id,
                            nrml_media.id,
                            reply_to_message_id=self.__sent_msg.id,
                        )
                        if self.__sent_msg:
                            await deleteMessage(nrml_media)
                    except Exception:
                        self.__sent_msg = nrml_media
                else:
                    self.__sent_msg = nrml_media
            elif is_video:
                key = "videos"
                duration = (await get_media_info(self.__up_path))[0]
                if thumb is None:
                    thumb = await take_ss(self.__up_path, duration)
                attach_cover = getattr(self.__listener, "attachment_path", None)
                if attach_cover and await aiopath.exists(attach_cover):
                    self.__current_cover = attach_cover
                else:
                    self.__current_cover = thumb
                if thumb is not None:
                    with Image.open(thumb) as img:
                        width, height = img.size
                else:
                    width = 480
                    height = 320
                try:
                    res_w, res_h = await get_video_resolution(self.__up_path)
                    if res_w and res_h:
                        width, height = res_w, res_h
                except Exception:
                    pass
                if not self.__up_path.upper().endswith(("MKV", "MP4")) and not re_match(
                    r".+\.0*\d+$", self.__up_path
                ):
                    new_path = f"{ospath.splitext(self.__up_path)[0]}.mp4"
                    await aiorename(self.__up_path, new_path)
                    self.__up_path = new_path
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                    self.__is_cancelled = True
                    return
                nrml_media = await self.__client.send_video(
                    chat_id=self.__sent_msg.chat.id,
                    reply_to_message_id=self.__sent_msg.id,
                    video=self.__up_path,
                    caption=cap_mono,
                    duration=duration,
                    width=width,
                    height=height,
                    thumb=thumb,
                    supports_streaming=True,
                    disable_notification=True,
                    progress=self.__upload_progress,
                )
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False) or not nrml_media:
                    self.__is_cancelled = True
                    return

                if (
                    not self.__prm_media
                    and self.__current_cover
                    and await aiopath.exists(self.__current_cover)
                ):
                    await self.__set_video_cover(
                        nrml_media, self.__current_cover, cap_mono
                    )

                if self.__prm_media and (
                    not self.__leechmsg
                    or (
                        self.__current_cover
                        and await aiopath.exists(self.__current_cover)
                    )
                ):
                    try:
                        self.__sent_msg = await bot.copy_message(
                            nrml_media.chat.id,
                            nrml_media.chat.id,
                            nrml_media.id,
                            reply_to_message_id=self.__sent_msg.id,
                        )
                        if self.__sent_msg:
                            if self.__current_cover and await aiopath.exists(
                                self.__current_cover
                            ):
                                await self.__set_video_cover(
                                    self.__sent_msg,
                                    self.__current_cover,
                                    cap_mono,
                                )
                            await deleteMessage(nrml_media)
                    except Exception:
                        self.__sent_msg = nrml_media
                else:
                    self.__sent_msg = nrml_media
            elif is_audio:
                key = "audios"
                duration, artist, title = await get_media_info(self.__up_path)
                if self.__is_cancelled:
                    return
                self.__sent_msg = await self.__client.send_audio(
                    chat_id=self.__sent_msg.chat.id,
                    reply_to_message_id=self.__sent_msg.id,
                    audio=self.__up_path,
                    caption=cap_mono,
                    duration=duration,
                    performer=artist,
                    title=title,
                    thumb=thumb,
                    disable_notification=True,
                    progress=self.__upload_progress,
                )
            else:
                key = "photos"
                if self.__is_cancelled:
                    return
                if not self.__up_path.lower().endswith(
                    (".jpg", ".jpeg", ".png", ".webp")
                ):
                    new_path = f"{self.__up_path}.jpg"
                    try:
                        await aiorename(self.__up_path, new_path)
                        self.__up_path = new_path
                    except Exception:
                        pass
                self.__sent_msg = await self.__client.send_photo(
                    chat_id=self.__sent_msg.chat.id,
                    reply_to_message_id=self.__sent_msg.id,
                    photo=self.__up_path,
                    caption=cap_mono,
                    disable_notification=True,
                    progress=self.__upload_progress,
                )

            if (
                not self.__is_cancelled
                and self.__media_group
                and (self.__sent_msg.video or self.__sent_msg.document)
            ):
                key = "documents" if self.__sent_msg.document else "videos"
                if match := re_match(
                    r".+(?=\.0*\d+$)|.+(?=\.part\d+\..+)", self.__up_path
                ):
                    pname = match.group(0)
                    if pname in self.__media_dict[key].keys():
                        self.__media_dict[key][pname].append(self.__sent_msg)
                    else:
                        self.__media_dict[key][pname] = [self.__sent_msg]
                    msgs = self.__media_dict[key][pname]
                    if len(msgs) == 10:
                        await self.__send_media_group(pname, key, msgs)
                    else:
                        self.__last_msg_in_group = True
            if self.__sent_msg:
                await self.__copy_file()

            if (
                self.__thumb is None
                and thumb is not None
                and await aiopath.exists(thumb)
            ):
                await aioremove(thumb)
                if (
                    (dir_name := ospath.dirname(thumb))
                    and not dir_name.startswith("Thumbnails")
                    and await aiopath.exists(dir_name)
                ):
                    try:
                        await rmdir(dir_name)
                    except OSError:
                        pass

            self.__retry_error = False
        except StopTransmission:
            self.__is_cancelled = True
            return
        except FloodWait as f:
            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                self.__is_cancelled = True
                return
            LOGGER.warning(str(f))
            await sleep(f.value)
        except Exception as err:
            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                self.__is_cancelled = True
                return
            self.__retry_error = True
            self.__processed_bytes = attempt_base_bytes
            self.__last_uploaded = 0
            if (
                self.__thumb is None
                and thumb is not None
                and await aiopath.exists(thumb)
            ):
                await aioremove(thumb)
                if (
                    (dir_name := ospath.dirname(thumb))
                    and dir_name != "Thumbnails"
                    and await aiopath.exists(dir_name)
                ):
                    try:
                        await rmdir(dir_name)
                    except OSError:
                        pass
            LOGGER.error(f"{format_exc()}. Path: {self.__up_path}")
            if (
                self.__prm_media
                and bot_state.user
                and hasattr(bot_state.user, "is_connected")
            ):
                try:
                    if not bot_state.user.is_connected:
                        await bot_state.user.connect()
                except Exception:
                    pass
            if "Telegram says: [400" in str(err) and key != "documents":
                return await self.__upload_file(cap_mono, file, True)
            raise err

    @property
    def speed(self):
        try:
            elapsed = time() - self.__start_time
            if elapsed <= 0:
                return 0
            return self.__last_uploaded / elapsed
        except Exception:
            return 0

    @property
    def processed_bytes(self):
        return self.__processed_bytes

    async def cancel_download(self):
        self.__is_cancelled = True
        if self.__listener is not None:
            self.__listener.is_cancelled = True
        LOGGER.info(f"Cancelling Upload: {self.name}")
        try:
            if self.__client:
                self.__client.stop_transmission()
            if bot_state.user and getattr(bot_state.user, "is_connected", False):
                bot_state.user.stop_transmission()
            bot.stop_transmission()
        except Exception:
            pass
        await self.__listener.onUploadError("Your Upload has been Stopped!")


# ============================================================================
# 2. PERSONAL GOOGLE DRIVE UPLOADER
# ============================================================================


class GoogleDriveHelper:

    def __init__(
        self,
        name=None,
        path=None,
        listener=None,
        user_id=None,
        use_user_token=True,
    ):
        self.__G_DRIVE_DIR_MIME_TYPE = "application/vnd.google-apps.folder"
        self.__G_DRIVE_BASE_DOWNLOAD_URL = (
            "https://drive.google.com/uc?id={}&export=download"
        )
        self.__G_DRIVE_DIR_BASE_DOWNLOAD_URL = (
            "https://drive.google.com/drive/folders/{}"
        )
        self.__listener = listener
        l_user = (
            (listener.message.from_user or listener.message.sender_chat)
            if listener
            else None
        )
        self.__user_id = (
            l_user.id
            if l_user and use_user_token
            else user_id
            if use_user_token
            else None
        )
        self.__path = path
        self.__total_files = 0
        self.__total_folders = 0
        self.__processed_bytes = 0
        self.__total_time = 0
        self.__alt_auth = False
        self.__is_uploading = False
        self.__is_cancelled = False
        self.__is_errored = False
        self.__status = None
        self.__updater = None
        self.__update_interval = 3
        self.__service = self.__authorize()
        self.__file_processed_bytes = 0
        self.name = name

    @property
    def speed(self):
        try:
            return self.__processed_bytes / self.__total_time
        except Exception:
            return 0

    @property
    def processed_bytes(self):
        return self.__processed_bytes

    def __authorize(self):
        credentials = None
        user_token_path = (
            f"tokens/{self.__user_id}.pickle"
            if self.__user_id and ospath.exists(f"tokens/{self.__user_id}.pickle")
            else None
        )
        if user_token_path:
            with open(user_token_path, "rb") as f:
                credentials = pload(f)
        elif ospath.exists("token.pickle"):
            with open("token.pickle", "rb") as f:
                credentials = pload(f)
        else:
            LOGGER.error("token.pickle not found!")
            return None
        return build("drive", "v3", credentials=credentials, cache_discovery=False)

    def __alt_authorize(self):
        if not self.__alt_auth:
            self.__alt_auth = True
            user_token_path = (
                f"tokens/{self.__user_id}.pickle"
                if self.__user_id and ospath.exists(f"tokens/{self.__user_id}.pickle")
                else "token.pickle"
            )
            if ospath.exists(user_token_path):
                with open(user_token_path, "rb") as f:
                    credentials = pload(f)
                return build(
                    "drive", "v3", credentials=credentials, cache_discovery=False
                )
        return None

    @staticmethod
    def getIdFromUrl(link):
        link = str(link).strip()
        if link == "root" or re_search(r"^[A-Za-z0-9_-]{10,}$", link):
            return link
        if "drive.google.com" not in link:
            raise IndexError("G-Drive ID not found.")
        patterns = (
            r"/folders/([-\w]+)",
            r"/file/d/([-\w]+)",
            r"[?&]id=([-\w]+)",
        )
        for pattern in patterns:
            res = re_search(pattern, link)
            if res:
                return res.group(1)
        parsed = urlparse(link)
        try:
            return parse_qs(parsed.query)["id"][0]
        except (KeyError, IndexError):
            raise IndexError("G-Drive ID not found.")

    @retry(
        wait=wait_exponential(multiplier=2, min=3, max=6),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
    )
    def getFolderData(self, file_id):
        if not self.__service:
            return None
        try:
            meta = (
                self.__service.files()
                .get(fileId=file_id, supportsAllDrives=True)
                .execute()
            )
            if meta.get("mimeType", "") == self.__G_DRIVE_DIR_MIME_TYPE:
                return meta.get("name")
        except Exception:
            return

    @retry(
        wait=wait_exponential(multiplier=2, min=3, max=6),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
    )
    def __set_permission(self, file_id):
        permissions = {
            "role": "reader",
            "type": "anyone",
            "value": None,
            "withLink": True,
        }
        return (
            self.__service.permissions()
            .create(fileId=file_id, body=permissions, supportsAllDrives=True)
            .execute()
        )

    async def __progress(self):
        if self.__status is not None:
            chunk_size = (
                self.__status.total_size * self.__status.progress()
                - self.__file_processed_bytes
            )
            self.__file_processed_bytes = (
                self.__status.total_size * self.__status.progress()
            )
            self.__processed_bytes += chunk_size
            self.__total_time += self.__update_interval

    def deletefile(self, link: str):
        try:
            file_id = self.getIdFromUrl(link)
        except (KeyError, IndexError, ValueError):
            return "Google Drive ID could not be found in the provided link"
        try:
            self.__service.files().delete(
                fileId=file_id, supportsAllDrives=True
            ).execute()
            return "Successfully deleted"
        except HttpError as err:
            if "File not found" in str(err) or "insufficientFilePermissions" in str(err):
                token_service = self.__alt_authorize()
                if token_service is not None:
                    self.__service = token_service
                    return self.deletefile(link)
            return str(err)

    def upload(self, file_name, size, gdrive_id):
        if not self.__service:
            async_to_sync(
                self.__listener.onUploadError,
                "Google Drive token.pickle not found! Upload your token.pickle in /usetting.",
            )
            return
        if not gdrive_id:
            gdrive_id = config_dict.get("GDRIVE_FOLDER_ID", "")
        self.__is_uploading = True
        item_path = f"{self.__path}/{file_name}"
        LOGGER.info(f"Uploading to Personal Google Drive: {item_path}")
        self.__updater = setInterval(self.__update_interval, self.__progress)
        mime_type = ""
        dir_id = None
        link = None
        try:
            if ospath.isfile(item_path):
                mime_type = get_mime_type(item_path)
                link = self.__upload_file(
                    item_path, file_name, mime_type, gdrive_id, is_dir=False
                )
                if self.__is_cancelled:
                    return
                if link is None:
                    raise Exception("Upload has been manually cancelled")
            else:
                mime_type = "Folder"
                dir_id = self.__create_directory(
                    ospath.basename(ospath.abspath(file_name)), gdrive_id
                )
                result = self.__upload_dir(item_path, dir_id)
                if result is None:
                    raise Exception("Upload has been manually cancelled!")
                link = self.__G_DRIVE_DIR_BASE_DOWNLOAD_URL.format(dir_id)
                if self.__is_cancelled:
                    return
        except Exception as err:
            if isinstance(err, RetryError):
                err = err.last_attempt.exception()
            err = str(err).replace(">", "").replace("<", "")
            async_to_sync(self.__listener.onUploadError, err)
            self.__is_errored = True
        finally:
            self.__updater.cancel()
            if self.__is_cancelled and not self.__is_errored:
                if mime_type == "Folder" and dir_id:
                    link = self.__G_DRIVE_DIR_BASE_DOWNLOAD_URL.format(dir_id)
                    self.deletefile(link)
                return
            elif self.__is_errored:
                return
            async_to_sync(
                self.__listener.onUploadComplete,
                link,
                size,
                self.__total_files,
                self.__total_folders,
                mime_type,
                file_name,
            )

    def __upload_dir(self, input_directory, dest_id):
        list_dirs = listdir(input_directory)
        if len(list_dirs) == 0:
            return dest_id
        new_id = None
        for item in list_dirs:
            current_file_name = ospath.join(input_directory, item)
            if ospath.isdir(current_file_name):
                current_dir_id = self.__create_directory(item, dest_id)
                new_id = self.__upload_dir(current_file_name, current_dir_id)
                self.__total_folders += 1
            else:
                mime_type = get_mime_type(current_file_name)
                file_name = current_file_name.split("/")[-1]
                self.__upload_file(current_file_name, file_name, mime_type, dest_id)
                self.__total_files += 1
                new_id = dest_id
            if self.__is_cancelled:
                break
        return new_id

    @retry(
        wait=wait_exponential(multiplier=2, min=3, max=6),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type(Exception),
    )
    def __create_directory(self, directory_name, dest_id):
        directory_name, _ = async_to_sync(
            format_filename, directory_name, self.__user_id, isMirror=True
        )
        file_metadata = {
            "name": directory_name,
            "description": "Uploaded by Save Restricted Bot",
            "mimeType": self.__G_DRIVE_DIR_MIME_TYPE,
        }
        if dest_id is not None:
            file_metadata["parents"] = [dest_id]
        file = (
            self.__service.files()
            .create(body=file_metadata, supportsAllDrives=True)
            .execute()
        )
        file_id = file.get("id")
        self.__set_permission(file_id)
        return file_id

    @retry(
        wait=wait_exponential(multiplier=2, min=3, max=6),
        stop=stop_after_attempt(3),
        retry=(retry_if_exception_type(Exception)),
    )
    def __upload_file(self, file_path, file_name, mime_type, dest_id, is_dir=True):
        file_name, _ = async_to_sync(
            format_filename, file_name, self.__user_id, isMirror=True
        )
        file_metadata = {
            "name": file_name,
            "description": "Uploaded by Save Restricted Bot",
            "mimeType": mime_type,
        }
        if dest_id is not None:
            file_metadata["parents"] = [dest_id]

        if ospath.getsize(file_path) == 0:
            media_body = MediaFileUpload(file_path, mimetype=mime_type, resumable=False)
            response = (
                self.__service.files()
                .create(
                    body=file_metadata, media_body=media_body, supportsAllDrives=True
                )
                .execute()
            )
            self.__set_permission(response["id"])
            drive_file = (
                self.__service.files()
                .get(fileId=response["id"], supportsAllDrives=True)
                .execute()
            )
            return self.__G_DRIVE_BASE_DOWNLOAD_URL.format(drive_file.get("id"))

        media_body = MediaFileUpload(
            file_path, mimetype=mime_type, resumable=True, chunksize=100 * 1024 * 1024
        )
        drive_file = self.__service.files().create(
            body=file_metadata, media_body=media_body, supportsAllDrives=True
        )
        response = None
        retries = 0
        while response is None and not self.__is_cancelled:
            try:
                self.__status, response = drive_file.next_chunk()
            except HttpError as err:
                if err.resp.status in [500, 502, 503, 504] and retries < 10:
                    retries += 1
                    continue
                raise err
        if self.__is_cancelled:
            return
        try:
            osremove(file_path)
        except Exception:
            pass
        self.__file_processed_bytes = 0
        self.__set_permission(response["id"])
        if not is_dir:
            drive_file = (
                self.__service.files()
                .get(fileId=response["id"], supportsAllDrives=True)
                .execute()
            )
            return self.__G_DRIVE_BASE_DOWNLOAD_URL.format(drive_file.get("id"))
        return

    def __escapes(self, estr):
        chars = ["\\", "'", '"', r"\a", r"\b", r"\f", r"\n", r"\r", r"\t"]
        for char in chars:
            estr = estr.replace(char, f"\\{char}")
        return estr.strip()

    def __drive_query(self, dir_id, fileName):
        try:
            query = f"'{dir_id}' in parents and name = '{fileName}' and trashed = false"
            return (
                self.__service.files()
                .list(
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                    q=query,
                    spaces="drive",
                    pageSize=50,
                    fields="files(id, name, mimeType, size)",
                    orderBy="folder, name asc",
                )
                .execute()
            )
        except Exception as err:
            LOGGER.error(err)
            return {"files": []}

    def drive_list(
        self,
        fileName,
        stopDup=False,
        noMulti=False,
        userId=None,
    ):
        fileName = self.__escapes(str(fileName))
        merged_dict = dict(list_drives_dict)
        if userId:
            user_settings = user_data.get(userId, {})
            user_drive_id = user_settings.get("GDRIVE_ID")
            user_index = user_settings.get("INDEX_URL") or ""
            if user_drive_id:
                merged_dict["User Default"] = {
                    "drive_id": user_drive_id,
                    "index_link": user_index,
                }
            if user_categories := async_to_sync(fetch_user_drive_categories, userId):
                merged_dict.update(user_categories)
        found = []
        for _, drives_dict in merged_dict.items():
            dir_id = drives_dict["drive_id"]
            response = self.__drive_query(dir_id, fileName)
            if response.get("files"):
                found.extend(response["files"])
                if noMulti:
                    break
        return found, len(found)

    async def cancel_download(self):
        self.__is_cancelled = True
        if self.__listener is not None:
            self.__listener.is_cancelled = True
        if self.__is_uploading:
            LOGGER.info(f"Cancelling Google Drive Upload: {self.name}")
            await self.__listener.onUploadError(
                "Your Google Drive upload has been stopped!"
            )


# ============================================================================
# 3. TASK LIFECYCLE LISTENER
# ============================================================================


class TaskListener:

    def __init__(
        self,
        message,
        isLeech=False,
        tag=None,
        sameDir=None,
        upPath="gd",
        join=False,
        drive_id=None,
        index_link=None,
        source_url=None,
        leech_utils=None,
        name="",
    ):
        if sameDir is None:
            sameDir = {}
        if leech_utils is None:
            leech_utils = {}
        self.message = message
        self.uid = message.id
        self.isLeech = isLeech
        self.upPath = upPath
        self.sameDir = sameDir
        self.tag = tag
        self.join = join
        self.newDir = ""
        self.dir = f"{DOWNLOAD_DIR}{self.uid}"
        self.isSuperGroup = message.chat.type in [
            ChatType.SUPERGROUP,
            ChatType.CHANNEL,
        ]
        self.isPrivate = message.chat.type == ChatType.PRIVATE
        user_obj = message.from_user or message.sender_chat
        self.user_id = user_obj.id if user_obj else message.chat.id
        self.user_dict = user_data.get(self.user_id, {})
        self.drive_id = drive_id
        self.index_link = index_link
        self.suproc = None
        self.source_url = (
            source_url
            if (source_url and str(source_url).startswith("http"))
            else f"https://t.me/share/url?url={rquote(str(source_url))}"
            if source_url
            else safe_msg_link(message)
        )
        self.upload_details = {"start_time": time()}
        self.leech_utils = leech_utils
        self.botpmmsg = None
        self.name = name
        self.attachment_path = None
        self.is_cancelled = False
        self.__error_sent = False
        self.__setModeEng()

    async def clean(self):
        try:
            if Interval:
                for intvl in list(Interval):
                    intvl.cancel()
                Interval.clear()
            await gather(sync_to_async(clean_all), delete_all_messages())
        except Exception:
            pass

    def __setModeEng(self):
        mode = f" #{'Telegram' if self.isLeech else 'GDrive'}"
        mode += " | #Restricted"
        self.upload_details["mode"] = mode

    async def onDownloadStart(self):
        if (
            config_dict.get("SEND_TO_PM", True) or self.user_dict.get("bot_pm", False)
        ) and not self.isPrivate and self.message.from_user:
            self.botpmmsg = await sendCustomMsg(
                self.user_id,
                f"🚀 <b>𝐓ᴀsᴋ 𝐒ᴛᴀʀᴛᴇᴅ!</b>\n\n"
                f"🔗 <a href='{safe_msg_link(self.message, self.source_url)}'>𝐕ɪᴇᴡ 𝐓ᴀsᴋ 𝐌ᴇssᴀɢᴇ</a>",
            )
        if DATABASE_URL := config_dict.get("DATABASE_URL"):
            await DbManger().update_pm_users(self.user_id)

    async def onDownloadComplete(self):
        if self.is_cancelled:
            return
        multi_links = False
        while True:
            if self.is_cancelled:
                return
            if self.sameDir:
                if self.sameDir["total"] in [1, 0] or (
                    self.sameDir["total"] > 1 and len(self.sameDir["tasks"]) > 1
                ):
                    break
            else:
                break
            await sleep(0.2)

        async with download_dict_lock:
            if self.is_cancelled or self.uid not in download_dict:
                return
            if self.sameDir and self.sameDir["total"] > 1:
                self.sameDir["tasks"].remove(self.uid)
                self.sameDir["total"] -= 1
                folder_name = self.sameDir["name"]
                spath = f"{self.dir}/{folder_name}"
                des_path = (
                    f"{DOWNLOAD_DIR}{list(self.sameDir['tasks'])[0]}/{folder_name}"
                )
                await makedirs(des_path, exist_ok=True)
                for item in listdir(spath):
                    if item.endswith((".aria2", ".!qB")):
                        continue
                    item_path = f"{self.dir}/{folder_name}/{item}"
                    if item in listdir(des_path):
                        await move(item_path, f"{des_path}/{self.uid}-{item}")
                    else:
                        await move(item_path, f"{des_path}/{item}")
                multi_links = True
            download = download_dict[self.uid]
            name = str(download.name()).replace("/", "")
            gid = download.gid()
        LOGGER.info(f"Download completed: {name}")

        if multi_links:
            await self.onUploadError("Downloaded! Waiting for other tasks...")
            return

        if (
            name == "None"
            or not await aiopath.exists(f"{self.dir}/{name}")
        ):
            files = listdir(self.dir)
            if not files:
                await self.onUploadError("Download failed: File not found on disk.")
                return
            name = files[-1]

        from media_tools import decode_url_filename

        clean_name = decode_url_filename(name)
        if clean_name and clean_name != name and await aiopath.exists(f"{self.dir}/{name}"):
            try:
                await aiorename(f"{self.dir}/{name}", f"{self.dir}/{clean_name}")
                name = clean_name
            except Exception:
                pass

        m_path = f"{self.dir}/{name}"
        if await aiopath.isdir(m_path):
            for dirpath, _, fnames in sorted(await sync_to_async(walk, m_path)):
                for fn in fnames:
                    clean_fn = decode_url_filename(fn)
                    if clean_fn and clean_fn != fn:
                        try:
                            await aiorename(
                                ospath.join(dirpath, fn),
                                ospath.join(dirpath, clean_fn),
                            )
                        except Exception:
                            pass

        if config_dict.get("BLOCK_ILLEGAL_CONTENT", True):
            is_banned, ban_reason = await scan_downloaded_path(
                m_path,
                source_url=str(self.source_url or ""),
                extra_text=f"{name} {self.name or ''}",
            )
            if is_banned:
                LOGGER.warning(
                    f"[SAFETY GUARD] Blocked illegal/18+ content for user {self.user_id}: {ban_reason} | Path: {m_path}"
                )
                await clean_download(self.dir)
                await self.onUploadError(
                    f"🚨 <b>Task Aborted: Prohibited Content Detected!</b>\n"
                    f"<b>Reason:</b> <code>{ban_reason}</code>\n\n"
                    f"⚠️ <i>Uploading illegal, CSAM, non-consensual, or 18+ adult content is strictly forbidden to protect the bot from bans.</i>"
                )
                return

        size = await get_path_size(m_path)
        user_dict = user_data.get(self.user_id, {})

        if self.join and await aiopath.isdir(m_path):
            await join_files(m_path)

        from admin_vip import is_owner_or_sudo, is_premium_user

        is_vip = is_owner_or_sudo(self.user_id) or is_premium_user(self.user_id)
        if is_vip:
            user_meta = str(user_dict.get("lmeta") or "").strip()
            user_attach = str(
                user_dict.get("lattach") or user_dict.get("lattachment") or ""
            ).strip()
        else:
            user_meta = ""
            user_attach = ""
        attach_local = None
        if user_attach:
            if await aiopath.exists(user_attach):
                attach_local = user_attach
            elif is_url(user_attach):
                try:
                    attach_local = await download_image_url(user_attach)
                except Exception as e:
                    LOGGER.warning(f"Failed to download attachment image: {e}")

        if attach_local and await aiopath.exists(attach_local):
            self.attachment_path = attach_local

        if user_meta or attach_local:
            try:
                await process_directory_metadata(
                    m_path, user_meta, attach_local, self
                )
                size = await get_path_size(m_path)
            except Exception as meta_err:
                LOGGER.error(f"Fast metadata/attachment error: {meta_err}")

        if self.is_cancelled:
            await clean_download(self.dir)
            return

        if self.isLeech:
            result = True
            max_split = getattr(bot_state, "MAX_SPLIT_SIZE", MAX_SPLIT_SIZE)
            LEECH_SPLIT_SIZE = user_dict.get("split_size", False) or max_split
            LEECH_SPLIT_SIZE = min(int(LEECH_SPLIT_SIZE), int(max_split))
            if size > LEECH_SPLIT_SIZE:
                LOGGER.info(f"Splitting: {name}")
                async with download_dict_lock:
                    download_dict[self.uid] = SplitStatus(name, size, gid, self)
                result = await self.proceed_split(m_path, LEECH_SPLIT_SIZE)
                if not result or self.is_cancelled:
                    return

        if self.is_cancelled:
            await clean_download(self.dir)
            return

        if self.isLeech:
            size = await get_path_size(self.dir)
            LOGGER.info(f"Leech Name: {name}")
            tg = TgUploader(name, self.dir, self)
            tg_upload_status = TelegramStatus(
                tg, size, self.message, gid, "up", self.upload_details
            )
            async with download_dict_lock:
                download_dict[self.uid] = tg_upload_status
            await update_all_messages()
            await tg.upload(size)
        elif self.upPath == "gd":
            size = await get_path_size(m_path)
            LOGGER.info(f"Upload Name: {name}")
            drive = GoogleDriveHelper(name, self.dir, self)
            upload_status = GdriveStatus(
                drive, size, self.message, gid, "up", self.upload_details
            )
            async with download_dict_lock:
                download_dict[self.uid] = upload_status
            await update_all_messages()
            await sync_to_async(drive.upload, name, size, self.drive_id)

    async def onUploadComplete(
        self, link, size, files, folders, mime_type, name
    ):
        from admin_vip import increment_daily_task_count

        try:
            await increment_daily_task_count(self.user_id)
        except Exception as e:
            LOGGER.warning(f"Failed to increment daily task count: {e}")

        user_id = self.user_id
        name, _ = await format_filename(name, user_id, isMirror=not self.isLeech)
        user_dict = user_data.get(user_id, {})
        msg = BotTheme(
            "GDRIVE_DONE" if not self.isLeech else "LEECH_DONE",
            Name=escape(name),
            Size=get_readable_file_size(size),
            Time=get_readable_time(time() - self.upload_details["start_time"]),
            Total=folders,
            Corrupt=mime_type,
            M_emic=files,
            In=mime_type,
            User=self.tag,
            Uid=f"{self.user_id}",
            Engine="Telegram MTProto" if self.isLeech else "Google Drive v3",
            Upload=self.upload_details["mode"],
        )
        if self.isLeech:
            if len(files) > 0:
                fmsg = ""
                for index, (tlink, tname) in enumerate(files.items(), start=1):
                    fmsg += f"{index}. <a href='{tlink}'>{escape(tname)}</a>\n"
                    if len(fmsg.encode() + msg.encode()) > 3900:
                        await sendMessage(self.message, msg + BotTheme("LEECH_FILES", Files=fmsg))
                        await sleep(1)
                        fmsg = ""
                if fmsg != "":
                    msg += f"\n{BotTheme('LEECH_FILES', Files=fmsg)}"
            if not self.isPrivate and (
                config_dict.get("SEND_TO_PM", True) or user_dict.get("bot_pm", False)
            ) and bot_state.bot_name:
                buttons = ButtonMaker()
                buttons.ubutton(
                    BotTheme("BOT_PM"), f"https://t.me/{bot_state.bot_name}"
                )
                buttons = buttons.build_menu(1)
            else:
                buttons = None
            await sendMessage(self.message, msg, buttons, "IMAGES")
            await send_log_channel_msg(msg)
        else:
            buttons = ButtonMaker()
            if link:
                buttons.ubutton(BotTheme("CLOUD_LINK"), link)
            if (
                Index_Link := self.index_link
                or user_dict.get("INDEX_URL")
                or config_dict.get("GDRIVE_INDEX_URL")
            ):
                share_url = f"{Index_Link.rstrip('/')}/{rquote(name)}"
                if mime_type == "Folder":
                    share_url += "/"
                    buttons.ubutton(BotTheme("INDEX_LINK_D"), share_url)
                else:
                    buttons.ubutton(BotTheme("INDEX_LINK_F"), share_url)
            await sendMessage(
                self.message, msg, buttons.build_menu(2), "IMAGES"
            )
            if (
                config_dict.get("SEND_TO_PM", True) or user_dict.get("bot_pm", False)
            ) and not self.isPrivate:
                await sendCustomMsg(
                    self.user_id, msg, buttons.build_menu(2), "IMAGES"
                )
            if config_dict.get("LOG_CHANNEL"):
                await sendMultiMessage(
                    str(config_dict["LOG_CHANNEL"]),
                    msg,
                    buttons.build_menu(2),
                    "IMAGES",
                )

        await clean_download(self.dir)
        async with download_dict_lock:
            if self.uid in download_dict.keys():
                del download_dict[self.uid]
            count = len(download_dict)
        if count == 0:
            await self.clean()
        else:
            await update_all_messages()

    async def onDownloadError(self, error, button=None):
        self.is_cancelled = True
        async with download_dict_lock:
            if self.uid in download_dict.keys():
                del download_dict[self.uid]
            count = len(download_dict)
            if self.sameDir and self.uid in self.sameDir["tasks"]:
                self.sameDir["tasks"].remove(self.uid)
                self.sameDir["total"] -= 1
        if not self.__error_sent:
            self.__error_sent = True
            msg = BotTheme(
                "STOP_BOT",
                u_men=self.tag,
                mode=self.upload_details["mode"],
                error=escape(str(error)),
            )
            await sendMessage(self.message, msg, button)
            await send_log_channel_msg(msg)
        if count == 0:
            await self.clean()
        else:
            await update_all_messages()
        await sleep(3)
        await clean_download(self.dir)

    async def onUploadError(self, error):
        self.is_cancelled = True
        async with download_dict_lock:
            if self.uid in download_dict.keys():
                del download_dict[self.uid]
            count = len(download_dict)
        if not self.__error_sent:
            self.__error_sent = True
            msg = BotTheme(
                "STOP_BOT",
                u_men=self.tag,
                mode=self.upload_details["mode"],
                error=escape(str(error)),
            )
            await sendMessage(self.message, msg)
            await send_log_channel_msg(msg)
        if count == 0:
            await self.clean()
        else:
            await update_all_messages()
        await sleep(3)
        await clean_download(self.dir)

    async def proceed_split(self, up_dir, l_size):
        sp = False
        max_split = getattr(bot_state, "MAX_SPLIT_SIZE", MAX_SPLIT_SIZE)
        for dirpath, _, files in sorted(await sync_to_async(walk, up_dir)):
            for file_ in files:
                f_path = ospath.join(dirpath, file_)
                if not await aiopath.exists(f_path):
                    continue
                f_size = await aiopath.getsize(f_path)
                if f_size > l_size:
                    if not sp:
                        sp = SplitStatus(
                            up_dir.rsplit("/", 1)[-1],
                            await get_path_size(up_dir),
                            self.uid,
                            self,
                        )
                        async with download_dict_lock:
                            download_dict[self.uid] = sp
                        await update_all_messages()
                    res = await split_file(
                        f_path, f_size, file_, dirpath, l_size, self
                    )
                    if not res:
                        return False
                    if res == "errored":
                        if f_size <= max_split:
                            continue
                        try:
                            await aioremove(f_path)
                        except Exception:
                            return False
                    elif await aiopath.exists(f_path):
                        await aioremove(f_path)
        return True
