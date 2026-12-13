#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import sleep, wrap_future
from html import escape
from re import match as re_match
from traceback import format_exc

from aiofiles import open as aiopen
from aiofiles.os import path as aiopath
from pyrogram.filters import command, regex
from pyrogram.handlers import CallbackQueryHandler, MessageHandler

import config as bot_state
from config import (
    DOWNLOAD_DIR,
    LOGGER,
    bot,
    bot_cache,
    categories_dict,
    config_dict,
    user_data,
)
from admin_vip import (
    check_premium_task_allowed,
    get_daily_completed_tasks,
    get_decrypt_key,
    get_free_daily_limit,
    get_multi_limit_ad_message,
    get_my_plan_view,
    get_premium_ad_message,
    get_task_limit_ad_message,
    is_owner_or_sudo,
    is_premium_mode,
    is_premium_user,
    resolve_owner_url,
)
from downloader import TelegramDownloadHelper
from helpers import (
    BotCommands,
    BotTheme,
    ButtonMaker,
    CustomFilters,
    MIRROR_HELP_MESSAGE,
    arg_parser,
    build_home_menu,
    deleteMessage,
    editMessage,
    editReplyMarkup,
    enforce_force_sub,
    extract_link_from_message,
    fetch_user_drive_categories,
    fetch_user_dumps,
    format_task_errors,
    get_all_args_message,
    get_leech_help_message,
    get_mirror_help_message,
    get_owner_button_url,
    get_stats,
    get_tg_link_content,
    getAllDownload,
    help_string,
    is_gdrive_link,
    is_telegram_link,
    is_url,
    new_task,
    open_category_btns,
    open_dump_btns,
    safe_msg_link,
    send_log_channel_msg,
    sendMessage,
    sync_to_async,
    task_utils,
)
from media_tools import is_prohibited_text
from uploader import GoogleDriveHelper, TaskListener


async def _extract_tg_bulk_links(message, start_idx=0, end_idx=0):
    reply_to = message.reply_to_message
    if not reply_to:
        return []
    raw_text = (reply_to.text or reply_to.caption or "").strip()
    links = [
        line.strip()
        for line in raw_text.splitlines()
        if line.strip()
        and (
            is_telegram_link(line.strip().split()[0])
            or is_url(line.strip().split()[0])
        )
    ]
    if start_idx and str(start_idx).isdigit():
        s = max(0, int(start_idx) - 1)
        links = links[s:]
    if end_idx and str(end_idx).isdigit():
        e = int(end_idx)
        links = links[:e]
    return links


@new_task
async def _save_restricted(
    client, message, isLeech=True, sameDir=None, bulk=None, is_batch_continuation=False
):
    if not await enforce_force_sub(client, message, action="start"):
        return

    if bulk is None:
        bulk = []

    text = (message.text or message.caption or "").split("\n")
    input_list = text[0].split(" ")

    arg_base = {
        "link": "",
        "-i": "0",
        "-m": "",
        "-sd": "",
        "-samedir": "",
        "-j": False,
        "-join": False,
        "-b": False,
        "-bulk": False,
        "-n": "",
        "-name": "",
        "-up": "",
        "-upload": "",
        "-id": "",
        "-index": "",
        "-c": "",
        "-category": "",
        "-ud": "",
        "-dump": "",
        "-t": "",
        "-thumb": "",
    }

    args = arg_parser(input_list[1:], arg_base)
    cmd = input_list[0].split("@")[0]

    try:
        multi = int(args["-i"])
    except Exception:
        multi = 0

    link = args["link"]
    folder_name = args["-m"] or args["-sd"] or args["-samedir"]
    join = args["-j"] or args["-join"]
    isBulk = args["-b"] or args["-bulk"]
    name = args["-n"] or args["-name"]
    up = args["-up"] or args["-upload"]
    drive_id = args["-id"]
    index_link = args["-index"]
    gd_cat = args["-c"] or args["-category"]
    user_dump = args["-ud"] or args["-dump"]
    thumb = args["-t"] or args["-thumb"]

    bulk_start = 0
    bulk_end = 0
    reply_to = None
    file_ = None
    session = ""

    user_id = (
        message.from_user.id
        if message.from_user
        else (message.sender_chat.id if message.sender_chat else 0)
    )
    user_settings = user_data.get(user_id, {})
    drive_id = drive_id or user_settings.get("GDRIVE_ID")
    index_link = index_link or user_settings.get("INDEX_URL")

    if isLeech and not up and user_settings.get("upload_dest") == "gd":
        if is_owner_or_sudo(user_id) or is_premium_user(user_id):
            isLeech = False

    if link and not bulk:
        range_match = re_match(
            r"^(https?://(?:t\.me|telegram\.me|telegram\.dog)/(?:c/\d+|[a-zA-Z0-9_]+))/(\d+)\s*-\s*(\d+)$",
            link.strip(),
        )
        if range_match:
            base_tg_url, start_id, end_id = (
                range_match.group(1),
                int(range_match.group(2)),
                int(range_match.group(3)),
            )
            if end_id >= start_id:
                range_links = [
                    f"{base_tg_url}/{mid}"
                    for mid in range(start_id, min(end_id + 1, start_id + 10))
                ]
                if len(range_links) > 1:
                    bulk = range_links
                    multi = len(bulk)
                    link = bulk[0]
                elif len(range_links) == 1:
                    link = range_links[0]
        elif multi > 1:
            single_match = re_match(
                r"^(https?://(?:t\.me|telegram\.me|telegram\.dog)/(?:c/\d+|[a-zA-Z0-9_]+))/(\d+)(?:\?.*)?$",
                link.strip(),
            )
            if single_match:
                base_tg_url = single_match.group(1)
                start_id = int(single_match.group(2))
                capped_multi = min(multi, 10)
                bulk = [
                    f"{base_tg_url}/{mid}"
                    for mid in range(start_id, start_id + capped_multi)
                ]
                multi = len(bulk)
                link = bulk[0]

    if not isinstance(isBulk, bool):
        dargs = isBulk.split(":")
        bulk_start = dargs[0] or 0
        if len(dargs) == 2:
            bulk_end = dargs[1] or 0
        isBulk = True

    if drive_id and is_gdrive_link(drive_id):
        drive_id = GoogleDriveHelper.getIdFromUrl(drive_id)

    if folder_name and not isBulk:
        folder_name = f"/{folder_name}"
        if sameDir is None:
            sameDir = {"total": multi, "tasks": set(), "name": folder_name}
        sameDir["tasks"].add(message.id)

    if len(text) > 1 and text[1].startswith("Tag: "):
        tag, id_ = text[1].split("Tag: ")[1].split()
        message.from_user = await client.get_users(id_)
        user_id = message.from_user.id
        try:
            await message.unpin()
        except Exception:
            pass
    if message.from_user:
        if username := message.from_user.username:
            tag = f"@{username}"
        else:
            tag = message.from_user.mention
    elif sender_chat := message.sender_chat:
        tag = sender_chat.title
    else:
        tag = "User"

    user_obj = message.from_user or message.sender_chat
    p_user_id = user_obj.id if user_obj else 0
    is_vip_user = is_owner_or_sudo(p_user_id) or is_premium_user(p_user_id)

    if not isLeech and is_premium_mode() and not is_vip_user:
        await resolve_owner_url()
        g_msg, g_btn = get_premium_ad_message(
            user_id=p_user_id,
            reason_title="𝐕𝐈𝐏 𝐂𝐎𝐌𝐌𝐀𝐍𝐃 𝐎𝐍𝐋𝐘 (𝐆𝐎𝐎𝐆𝐋𝐄 𝐃𝐑𝐈𝐕𝐄)",
            reason_desc=(
                f"The <code>{escape(cmd)}</code> command is restricted to <b>VIP Premium Members</b> only! "
                f"Free Users can use the <code>/dl</code> command or send a direct link to save files to Telegram (up to 2 GB)."
            ),
            tag=tag,
        )
        await sendMessage(message, g_msg, g_btn.build_menu(2) if g_btn else None)
        return

    if (multi > 1 or isBulk or len(bulk) > 1) and not is_vip_user:
        m_msg, m_btn = get_multi_limit_ad_message(p_user_id, max(multi, 2), 1, tag)
        await sendMessage(message, m_msg, m_btn.build_menu(2) if m_btn else None)
        return

    if multi > 10:
        multi = 10
        if not is_batch_continuation:
            await sendMessage(
                message,
                "ℹ️ <b>𝐁ᴀᴛᴄʜ 𝐋ɪᴍɪᴛ 𝐍ᴏᴛɪᴄᴇ:</b> <i>Maximum <b>10 files</b> are supported per batch. Processing first 10 files sequentially in queue mode!</i>",
            )
    if len(bulk) > 10:
        bulk = bulk[:10]

    if is_premium_mode():
        if not is_vip_user:
            completed_today = get_daily_completed_tasks(p_user_id)
            free_limit = get_free_daily_limit()
            try:
                active_tasks = (
                    len(await getAllDownload("all", p_user_id))
                    if await getAllDownload("all", p_user_id)
                    else 0
                )
            except Exception:
                active_tasks = 0
            if (completed_today + active_tasks) >= free_limit:
                p_msg, p_btn = get_task_limit_ad_message(p_user_id, tag)
                await sendMessage(message, p_msg, p_btn.build_menu(2) if p_btn else None)
                return

    if isBulk:
        bulk = await _extract_tg_bulk_links(message, bulk_start, bulk_end)
        if not bulk:
            await sendMessage(
                message,
                "𝐑ᴇᴘʟʏ ᴛᴏ ᴀ ᴍᴇssᴀɢᴇ ᴄᴏɴᴛᴀɪɴɪɴɢ 𝐓ᴇʟᴇɢʀᴀᴍ ʀᴇsᴛʀɪᴄᴛᴇᴅ ʟɪɴᴋs sᴇᴘᴀʀᴀᴛᴇᴅ ʙʏ ɴᴇᴡ ʟɪɴᴇ!",
            )
            return
        if len(bulk) > 10:
            bulk = bulk[:10]
            await sendMessage(
                message,
                "ℹ️ <b>𝐁ᴀᴛᴄʜ 𝐋ɪᴍɪᴛ 𝐍ᴏᴛɪᴄᴇ:</b> <i>Maximum <b>10 files</b> are supported per batch. Processing first 10 files sequentially in queue mode!</i>",
            )
        b_msg = input_list[:1]
        b_msg.append(f"{bulk[0]} -i {len(bulk)}")
        nextmsg = await sendMessage(message, " ".join(b_msg))
        if not nextmsg or isinstance(nextmsg, str):
            return
        nextmsg = await client.get_messages(
            chat_id=message.chat.id, message_ids=nextmsg.id
        )
        nextmsg.from_user = message.from_user
        _save_restricted(client, nextmsg, isLeech, sameDir, bulk)
        return

    if len(bulk) != 0:
        del bulk[0]

    @new_task
    async def __run_multi():
        batch_map = bot_cache.setdefault("batch_info", {})
        if multi <= 1:
            if not is_batch_continuation:
                batch_map.pop(p_user_id, None)
            return
        if not is_batch_continuation or p_user_id not in batch_map:
            batch_map[p_user_id] = {"current": 1, "total": multi}
        else:
            b_tot = batch_map[p_user_id].get("total", multi)
            batch_map[p_user_id]["current"] = max(1, b_tot - multi + 1)

        bot_cache.setdefault("active_batch_users", set()).add(p_user_id)
        await sleep(4)
        while await getAllDownload("all", p_user_id):
            if p_user_id not in bot_cache.get("active_batch_users", set()):
                batch_map.pop(p_user_id, None)
                return
            await sleep(3)
        if p_user_id not in bot_cache.get("active_batch_users", set()):
            batch_map.pop(p_user_id, None)
            return
        if (multi - 1) <= 1:
            bot_cache.get("active_batch_users", set()).discard(p_user_id)
            if p_user_id in batch_map:
                batch_map[p_user_id]["current"] = batch_map[p_user_id].get("total", 2)
        if len(bulk) != 0:
            msg = input_list[:1]
            msg.append(f"{bulk[0]} -i {multi - 1}")
            nextmsg = await sendMessage(message, " ".join(msg))
        else:
            if not message.reply_to_message_id:
                batch_map.pop(p_user_id, None)
                bot_cache.get("active_batch_users", set()).discard(p_user_id)
                return
            msg = [s.strip() for s in input_list]
            if "-i" in msg:
                index = msg.index("-i")
                if index + 1 < len(msg):
                    msg[index + 1] = f"{multi - 1}"
            nextmsg = await client.get_messages(
                chat_id=message.chat.id, message_ids=message.reply_to_message_id + 1
            )
            if not nextmsg or getattr(nextmsg, "empty", False):
                batch_map.pop(p_user_id, None)
                bot_cache.get("active_batch_users", set()).discard(p_user_id)
                return
            nextmsg = await sendMessage(nextmsg, " ".join(msg))
        if not nextmsg or isinstance(nextmsg, str):
            batch_map.pop(p_user_id, None)
            bot_cache.get("active_batch_users", set()).discard(p_user_id)
            return
        nextmsg = await client.get_messages(
            chat_id=message.chat.id, message_ids=nextmsg.id
        )
        if folder_name:
            sameDir["tasks"].add(nextmsg.id)
        nextmsg.from_user = message.from_user
        await sleep(2)
        _save_restricted(
            client, nextmsg, isLeech, sameDir, bulk, is_batch_continuation=True
        )

    path = f"{DOWNLOAD_DIR}{message.id}{folder_name}"

    _DOWNLOADABLE_TG_MEDIA = (
        "document",
        "video",
        "audio",
        "photo",
        "voice",
        "video_note",
        "animation",
        "sticker",
    )

    decrypter = None
    reply_to = message.reply_to_message
    org_link = None

    if reply_to:
        if (
            reply_to.media
            and getattr(reply_to.media, "value", str(reply_to.media))
            in _DOWNLOADABLE_TG_MEDIA
        ):
            file_ = getattr(reply_to, reply_to.media.value, None)
            if file_ is not None and not hasattr(file_, "file_unique_id"):
                file_ = None
            if file_ is not None:
                if not name and link and not is_url(link) and not is_telegram_link(link):
                    name = link
                link = ""
        else:
            file_ = None

        if file_ is None:
            extracted_link = extract_link_from_message(reply_to)
            if extracted_link and not is_telegram_link(link):
                if link and not name:
                    name = link
                link = extracted_link.strip()
            elif not link:
                reply_text = (reply_to.text or reply_to.caption or "").strip()
                if reply_text:
                    first_line = reply_text.split("\n", 1)[0].strip()
                    if is_telegram_link(first_line):
                        link = first_line

    if link and is_telegram_link(link):
        org_link = link
        try:
            tg_msg, session = await get_tg_link_content(link, user_id)
            if tg_msg is None and session == "":
                decrypter, is_cancelled = await wrap_future(
                    get_decrypt_key(client, message)
                )
                if is_cancelled:
                    return
                tg_msg, session = await get_tg_link_content(
                    link, user_id, decrypter
                )
            if tg_msg:
                reply_to = tg_msg
                if (
                    reply_to.media
                    and getattr(reply_to.media, "value", str(reply_to.media))
                    in _DOWNLOADABLE_TG_MEDIA
                ):
                    file_ = getattr(reply_to, reply_to.media.value, None)
                    if file_ is not None and not hasattr(file_, "file_unique_id"):
                        file_ = None
                    if file_ is not None:
                        link = ""
        except Exception as e:
            LOGGER.info(format_exc())
            await sendMessage(message, f"<b>⚠️ 𝐄ʀʀᴏʀ:</b> <i>{e}</i>")
            return

    if file_ is None:
        btn = ButtonMaker()
        mode_str = "leech" if isLeech else "mirror"
        help_msg = (
            get_leech_help_message(cmd)
            if isLeech
            else get_mirror_help_message(cmd)
        )
        clean_cmd_name = cmd.replace("/", "").replace(" ", "")
        btn.ibutton(
            "📖 𝐂ʟɪᴄᴋ Hᴇʀᴇ Fᴏʀ Aʟʟ Aʀɢᴜᴍᴇɴᴛs",
            f"srbot {user_id} help ALL_ARGS {mode_str} {clean_cmd_name}",
        )
        btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close")
        await sendMessage(message, help_msg, btn.build_menu(1))
        return

    if is_premium_mode():
        p_allowed, p_msg, p_btn = await check_premium_task_allowed(
            user_id=p_user_id,
            isLeech=isLeech,
            file_=file_,
            tag=tag,
        )
        if not p_allowed:
            await sendMessage(message, p_msg, p_btn.build_menu(2) if p_btn else None)
            return

    error_msg = []
    error_button = None
    if is_batch_continuation:
        bot_cache.get("active_batch_users", set()).discard(p_user_id)
    task_utilis_msg, error_button = await task_utils(message)
    if task_utilis_msg:
        error_msg.extend(task_utilis_msg)

    if error_msg:
        bot_cache.get("active_batch_users", set()).discard(p_user_id)
        final_msg = format_task_errors(
            tag, error_msg, mode=f"#{'Telegram' if isLeech else 'GDrive'} | #Restricted"
        )
        if error_button is not None:
            error_button = error_button.build_menu(2)
        await sendMessage(message, final_msg, error_button)
        return

    __run_multi()

    if config_dict.get("BLOCK_ILLEGAL_CONTENT", True):
        tg_fname = getattr(file_, "file_name", "") if file_ is not None else ""
        rply_cap = (
            (getattr(reply_to, "caption", "") or getattr(reply_to, "text", ""))
            if reply_to
            else ""
        )
        proh_target = f"{name or ''} {org_link or ''} {tg_fname} {rply_cap} {message.text or ''} {message.caption or ''}"
        banned, reason = is_prohibited_text(proh_target)
        if banned:
            LOGGER.warning(
                f"[SAFETY GUARD] Pre-download block: {reason} for user {user_id}"
            )
            await sendMessage(
                message,
                f"🚨 <b>Task Rejected: Prohibited Content Detected!</b>\n\n"
                f"<b>Reason:</b> <code>{reason}</code>\n\n"
                f"⚠️ <i>Downloading or uploading prohibited content (CSAM / CP / Rape / 18+ Ban Risk) is strictly forbidden.</i>",
            )
            return

    if not isLeech:
        up = "gd"
        user_tds = await fetch_user_drive_categories(user_id)
        all_categories = {**categories_dict, **user_tds}
        if not drive_id and gd_cat:
            drive_id, index_link = next(
                (
                    (drive_dict["drive_id"], drive_dict["index_link"])
                    for drive_name, drive_dict in all_categories.items()
                    if drive_name.casefold() == gd_cat.replace("_", " ").casefold()
                ),
                ("", ""),
            )
        if not drive_id and len(user_tds) == 1:
            drive_id, index_link = next(iter(user_tds.values())).values()
        elif not drive_id and len(all_categories) > 1:
            drive_id, index_link, is_cancelled = await open_category_btns(message)
            if is_cancelled:
                return
        if drive_id and not await sync_to_async(
            GoogleDriveHelper(user_id=user_id).getFolderData, drive_id
        ):
            return await sendMessage(message, "𝐆ᴏᴏɢʟᴇ 𝐃ʀɪᴠᴇ 𝐈ᴅ 𝐕ᴀʟɪᴅᴀᴛɪᴏɴ 𝐅ᴀɪʟᴇᴅ‼")
        if not (config_dict.get("GDRIVE_FOLDER_ID") or drive_id):
            await sendMessage(
                message,
                "⚠️ <b>𝐆𝐃𝐑𝐈𝐕𝐄_𝐅𝐎𝐋𝐃𝐄𝐑_𝐈𝐃 𝐍ᴏᴛ 𝐂ᴏɴғɪɢᴜʀᴇᴅ!</b>\n<i>Add your Personal Google Drive Folder ID & token.pickle in <code>/usetting</code>.</i>",
            )
            return
    else:
        if user_dump and (
            (
                isinstance(user_dump, str)
                and (user_dump.isdigit() or user_dump.startswith("-"))
            )
            or (isinstance(user_dump, int) and not isinstance(user_dump, bool))
        ):
            up = int(user_dump)
        elif isinstance(user_dump, str) and user_dump.startswith("@"):
            up = user_dump
        elif ldumps := await fetch_user_dumps(user_id):
            if isinstance(user_dump, str) and user_dump.casefold() == "all":
                up = [dump_id for dump_id in ldumps.values()]
            elif user_dump and isinstance(user_dump, str):
                up = next(
                    (
                        dump_id
                        for name_, dump_id in ldumps.items()
                        if user_dump.casefold() == name_.casefold()
                    ),
                    "",
                )
            else:
                up = ""
            if not up and len(ldumps) == 1:
                up = next(iter(ldumps.values()))
            elif not up:
                up, is_cancelled = await open_dump_btns(message)
                if is_cancelled:
                    return

    listener = TaskListener(
        message,
        isLeech=isLeech,
        tag=tag,
        sameDir=sameDir,
        upPath=up,
        join=join,
        drive_id=drive_id,
        index_link=index_link,
        source_url=org_link or safe_msg_link(message),
        leech_utils={"screenshots": 0, "thumb": thumb},
        name=name,
    )

    src_link_display = org_link or safe_msg_link(message) or "Direct Media"
    await send_log_channel_msg(
        f"🟢 <b><u>#TaskStarted — 𝐍ᴇᴡ 𝐓ᴀsᴋ 𝐐ᴜᴇᴜᴇᴅ</u></b>\n\n"
        f"┎ 👤 <b>𝐔sᴇʀ :</b> {tag} (<code>{user_id}</code>)\n"
        f"┠ ⚙️ <b>𝐌ᴏᴅᴇ :</b> <code>{'Telegram (/dl)' if isLeech else 'Google Drive (/gdrive)'}</code>\n"
        f"┖ 🔗 <b>𝐒ᴏᴜʀᴄᴇ :</b> <code>{escape(str(src_link_display))}</code>"
    )
    await TelegramDownloadHelper(listener).add_download(
        reply_to, f"{path}/", name, session, decrypter
    )


@new_task
async def srbot_cb(client, query):
    message = query.message
    user_id = query.from_user.id
    data = query.data.split()
    if user_id != int(data[1]):
        return await query.answer(
            text="⚠️ 𝐀ᴄᴄᴇss 𝐃ᴇɴɪᴇᴅ! 𝐍ᴏᴛ 𝐘ᴏᴜʀ 𝐌ᴇɴᴜ.", show_alert=True
        )
    if data[2] != "close":
        if not await enforce_force_sub(client, query, action="start"):
            return
    if data[2] == "logdisplay":
        if not is_owner_or_sudo(user_id):
            return await query.answer(
                "❌ Only Bot Admins can view logs!", show_alert=True
            )
        if not await aiopath.isfile("log.txt"):
            return await query.answer("⚠️ Log file not found!", show_alert=True)
        await query.answer()
        async with aiopen("log.txt", "r") as f:
            logFileLines = (await f.read()).splitlines()

        def parseline(line):
            try:
                return "[" + line.split("] [", 1)[1]
            except IndexError:
                return line

        ind, Loglines = 1, ""
        try:
            while len(Loglines) <= 3500:
                Loglines = parseline(logFileLines[-ind]) + "\n" + Loglines
                if ind == len(logFileLines):
                    break
                ind += 1
            startLine = f"<b>𝐒ʜᴏᴡɪɴɢ 𝐋ᴀsᴛ {ind} 𝐋ɪɴᴇs ғʀᴏᴍ ʟᴏɢ.ᴛxᴛ:</b> \n\n----------<b>𝐒ᴛᴀʀᴛ 𝐋ᴏɢ</b>----------\n\n"
            endLine = "\n----------<b>𝐄ɴᴅ 𝐋ᴏɢ</b>----------"
            btn = ButtonMaker()
            btn.ibutton("𝐂ʟᴏsᴇ", f"srbot {user_id} close")
            await sendMessage(
                message, startLine + escape(Loglines) + endLine, btn.build_menu(1)
            )
            await editReplyMarkup(message, None)
        except Exception as err:
            LOGGER.error(f"TG Log Display : {str(err)}")
    elif data[2] == "botpm":
        await query.answer(url=f"https://t.me/{bot_state.bot_name}?start=dl")
    elif data[2] == "help":
        await query.answer()
        topic = data[3]
        btn = ButtonMaker()
        mode_str = data[4] if len(data) > 4 else "leech"
        clean_cmd_name = (
            data[5]
            if len(data) > 5
            else ("dl" if "leech" in mode_str else "gdrive")
        )
        cmd_prefix = f"/{clean_cmd_name}"
        if topic == "ALL_ARGS":
            msg = get_all_args_message(cmd_prefix)
            btn.ibutton(
                "🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐔sᴀɢᴇ",
                f"srbot {user_id} help USAGE {mode_str} {clean_cmd_name}",
            )
            btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close")
            await editMessage(message, msg, btn.build_menu(2))
        elif topic == "USAGE":
            msg = (
                get_leech_help_message(cmd_prefix)
                if mode_str == "leech"
                else get_mirror_help_message(cmd_prefix)
            )
            btn.ibutton(
                "📖 𝐂ʟɪᴄᴋ Hᴇʀᴇ Fᴏʀ Aʟʟ Aʀɢᴜᴍᴇɴᴛs",
                f"srbot {user_id} help ALL_ARGS {mode_str} {clean_cmd_name}",
            )
            btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close")
            await editMessage(message, msg, btn.build_menu(1))
        elif topic == "MIRROR":
            msg = MIRROR_HELP_MESSAGE[1][:4000]
            btn.ibutton("𝐂ʟᴏsᴇ", f"srbot {user_id} close")
            await editMessage(message, msg, btn.build_menu(1))
    elif data[2] == "home":
        sub = data[3] if len(data) > 3 else "main"
        await query.answer()
        if sub == "main":
            await editMessage(
                message,
                BotTheme("START_MSG"),
                build_home_menu(user_id),
                "IMAGES",
            )
        elif sub == "about":
            btn = ButtonMaker()
            b1_name = config_dict.get("START_BTN1_NAME") or BotTheme("START_BTN1_NAME")
            b1_url = get_owner_button_url()
            b2_name = config_dict.get("START_BTN2_NAME") or BotTheme("START_BTN2_NAME")
            b2_url = config_dict.get("START_BTN2_URL") or BotTheme("START_BTN2_URL")
            if b1_name and b1_url:
                btn.ubutton(b1_name, b1_url)
            if b2_name and b2_url:
                btn.ubutton(b2_name, b2_url)
            btn.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main", position="footer")
            btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
            await editMessage(
                message,
                BotTheme("ABOUT_MSG"),
                btn.build_menu(b_cols=2, f_cols=2),
                "IMAGES",
            )
        elif sub == "myplan":
            msg, reply_markup = await get_my_plan_view(query.from_user)
            await editMessage(message, msg, reply_markup, "IMAGES")
        elif sub == "uset":
            from settings import update_user_settings, uset_handler_dict

            uset_handler_dict[user_id] = False
            await update_user_settings(query)
        elif sub == "bset":
            if not await CustomFilters.sudo("", query):
                return await query.answer("🚫 Owner & Sudo Admins Only!", show_alert=True)
            from settings import bset_handler_dict, update_buttons

            bset_handler_dict[message.chat.id] = False
            await update_buttons(message)
        elif sub == "restart":
            if not await CustomFilters.sudo("", query):
                return await query.answer("🚫 Owner & Sudo Admins Only!", show_alert=True)
            restart_fn = getattr(bot_state, "restart_bot", None)
            if restart_fn:
                await restart_fn(bot, message)
        elif sub == "gensess":
            has_saved_sess = bool(user_data.get(user_id, {}).get("usess"))
            btn = ButtonMaker()
            btn.ibutton("⚡ 𝐆ᴇɴᴇʀᴀᴛᴇ 𝐒ᴇssɪᴏɴ 𝐍ᴏᴡ", f"genstring {user_id} start", position="header")
            btn.ibutton("🔐 𝐎ᴘᴇɴ 𝐒ᴇssɪᴏɴ 𝐒ᴇᴛᴛɪɴɢs", f"userset {user_id} usess")
            btn.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main")
            btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
            await editMessage(
                message,
                f"🔐 <b><u>𝐔sᴇʀ 𝐒ᴇssɪᴏɴ 𝐆ᴇɴᴇʀᴀᴛᴏʀ & 𝐌ᴀɴᴀɢᴇʀ</u></b>\n\n"
                f"📊 <b>Current Status :</b> <code>{'Session Saved & Active ✅' if has_saved_sess else 'Not Configured ❌'}</code>\n\n"
                f"ℹ️ <b><u>Why Do You Need a User Session?</u></b>\n"
                f"• Required to save restricted posts from <b>Private Channels & Groups</b> where the bot is not an admin.\n"
                f"• Your session is 100% private and used only when you request a restricted link.\n\n"
                f"📌 <b><u>How It Works :</u></b>\n"
                f"1️⃣ Click <b>⚡ Generate Session Now</b> below.\n"
                f"2️⃣ Send your Phone Number with country code (e.g. <code>+919876543210</code>).\n"
                f"3️⃣ Enter the 5-digit OTP with spaces (e.g. <code>1 2 3 4 5</code>) & 2FA password (if enabled).\n"
                f"4️⃣ Your session will be automatically saved to your account!",
                btn.build_menu(b_cols=2, h_cols=1, f_cols=1),
            )
    elif data[2] == "guide":
        btn = ButtonMaker()
        btn.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐆ᴜɪᴅᴇ", f"srbot {user_id} guide home")
        btn.ibutton("🏠 𝐇ᴏᴍᴇ 𝐌ᴇɴᴜ", f"srbot {user_id} home main")
        btn.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
        if data[3] == "basic":
            await editMessage(message, help_string[0], btn.build_menu(b_cols=2, f_cols=1))
        elif data[3] == "users":
            await editMessage(message, help_string[1], btn.build_menu(b_cols=2, f_cols=1))
        elif data[3] == "miscs":
            await editMessage(message, help_string[3], btn.build_menu(b_cols=2, f_cols=1))
        elif data[3] == "admin":
            if not await CustomFilters.sudo("", query):
                return await query.answer(
                    "🚫 𝐎ᴡɴᴇʀ & 𝐒ᴜᴅᴏ 𝐀ᴅᴍɪɴs 𝐎ɴʟʏ!", show_alert=True
                )
            await editMessage(message, help_string[2], btn.build_menu(b_cols=2, f_cols=1))
        else:
            buttons = ButtonMaker()
            buttons.ibutton("⚡ 𝐁ᴀsɪᴄ 𝐂ᴏᴍᴍᴀɴᴅs", f"srbot {user_id} guide basic")
            buttons.ibutton("⚙️ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs", f"srbot {user_id} guide users")
            buttons.ibutton("🛠️ 𝐒ʏsᴛᴇᴍ & 𝐌ɪsᴄ", f"srbot {user_id} guide miscs")
            buttons.ibutton("👑 𝐀ᴅᴍɪɴ 𝐂ᴏᴍᴍᴀɴᴅs", f"srbot {user_id} guide admin")
            buttons.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main", position="footer")
            buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
            await editMessage(
                message,
                "📖 <b><u>𝐈ɴᴛᴇʀᴀᴄᴛɪᴠᴇ 𝐇ᴇʟᴘ & 𝐂ᴏᴍᴍᴀɴᴅ 𝐆ᴜɪᴅᴇ</u></b>\n\n"
                "╭───────────────────⋗\n"
                "├• ⚡ <b>Basic Commands :</b> How to save links, batch mode & flags\n"
                "├• ⚙️ <b>User Settings :</b> Normal & Advance customization tools\n"
                "├• 🛠️ <b>System & Misc :</b> Live status, stats, ping & speed checks\n"
                "├• 👑 <b>Admin Commands :</b> Bot settings, VIP management & broadcast\n"
                "╰───────────────────⋗\n\n"
                "<i>👇 Select a category below to view detailed instructions and examples:</i>",
                buttons.build_menu(b_cols=2, f_cols=2),
            )
        await query.answer()
    elif data[2] == "stats":
        await query.answer()
        msg, btn = await get_stats(query, data[3] if len(data) > 3 else "home")
        await editMessage(message, msg, btn, "IMAGES")
    else:
        await query.answer()
        await deleteMessage(message)
        if message.reply_to_message:
            await deleteMessage(message.reply_to_message)
            if message.reply_to_message.reply_to_message:
                await deleteMessage(message.reply_to_message.reply_to_message)


async def mirror_restricted(client, message):
    _save_restricted(client, message, isLeech=False)


async def leech_restricted(client, message):
    _save_restricted(client, message, isLeech=True)


async def direct_tg_link_handler(client, message):
    from settings import bset_handler_dict, uset_handler_dict
    from admin_vip import session_dict

    uid = message.from_user.id if message.from_user else 0
    if uset_handler_dict.get(uid) or bset_handler_dict.get(message.chat.id) or message.chat.id in session_dict:
        return
    txt = (message.text or "").strip()
    if not txt or txt.startswith("/"):
        return
    first_token = txt.split()[0]
    if is_telegram_link(first_token):
        message.text = f"/{BotCommands.SaveCommand[0]} {txt}"
        _save_restricted(client, message, isLeech=True)


bot.add_handler(
    MessageHandler(
        mirror_restricted,
        filters=command(BotCommands.MirrorCommand)
        & CustomFilters.authorized
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    MessageHandler(
        leech_restricted,
        filters=command(BotCommands.SaveCommand)
        & CustomFilters.authorized
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(
    MessageHandler(
        direct_tg_link_handler,
        filters=regex(r"^https?://(?:t\.me|telegram\.me|telegram\.dog)/")
        & CustomFilters.authorized
        & ~CustomFilters.blacklisted,
    )
)
bot.add_handler(CallbackQueryHandler(srbot_cb, filters=regex(r"^srbot")))
