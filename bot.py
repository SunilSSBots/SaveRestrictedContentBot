#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import create_subprocess_exec, gather
from datetime import datetime
from os import environ, execl as osexecl
from shutil import which as shwhich
from sys import executable
from time import time

from aiofiles import open as aiopen
from aiofiles.os import path as aiopath, remove as aioremove
from aiohttp import web
from pyrogram import idle
from pyrogram.filters import command, regex
from pyrogram.handlers import CallbackQueryHandler, MessageHandler
from pyrogram.types import BotCommand
from pytz import timezone

import config as bot_state
from config import (
    DATABASE_URL,
    EXTRA_BOT_CLIENTS,
    IS_PREMIUM_USER,
    Interval,
    LOGGER,
    bot,
    config_dict,
    user,
)
from database import DbManger
from helpers import (
    BotCommands,
    BotTheme,
    ButtonMaker,
    CustomFilters,
    build_fsub_Gate_view,
    build_home_menu,
    editMessage,
    enforce_force_sub,
    get_stats,
    get_unjoined_fsub_channels,
    new_thread,
    send_log_channel_msg,
    sendFile,
    sendMessage,
    sync_to_async,
)
from media_tools import clean_all, start_cleanup
import admin_vip
import save_restricted  # noqa: F401
import settings

_HEALTH_RUNNER = None


async def _health_handler(_request):
    return web.json_response(
        {
            "status": "online",
            "bot": f"@{bot_state.bot_name}" if bot_state.bot_name else "starting",
            "developer": "Sunil Sharma 2.0",
            "updates": "@SSBotsUpdates",
        }
    )


async def _start_health_server():
    global _HEALTH_RUNNER
    try:
        port = int(environ.get("PORT", "8080"))
    except ValueError:
        port = 8080
    app = web.Application()
    app.router.add_get("/", _health_handler)
    app.router.add_get("/health", _health_handler)
    runner = web.AppRunner(app, access_log=None)
    await runner.setup()
    try:
        site = web.TCPSite(runner, "0.0.0.0", port)
        await site.start()
        _HEALTH_RUNNER = runner
        LOGGER.info(f"Healthcheck Web Server     : Listening on 0.0.0.0:{port} ✅")
    except OSError as err:
        await runner.cleanup()
        LOGGER.warning(
            f"Healthcheck Web Server     : Port {port} busy ({err}) — continuing in worker mode"
        )


async def _stop_health_server():
    global _HEALTH_RUNNER
    if _HEALTH_RUNNER is not None:
        try:
            await _HEALTH_RUNNER.cleanup()
        except Exception:
            pass
        _HEALTH_RUNNER = None


async def start(client, message):
    user_obj = message.from_user or message.sender_chat
    userid = user_obj.id if user_obj else message.chat.id
    is_new_user = False
    seen_set = bot_state.bot_cache.setdefault("seen_pm_users", set())
    if message.from_user:
        if DATABASE_URL:
            is_new_user = bool(await DbManger().update_pm_users(message.from_user.id))
            seen_set.add(message.from_user.id)
        elif message.from_user.id not in seen_set and message.from_user.id not in bot_state.user_data:
            seen_set.add(message.from_user.id)
            is_new_user = True

    if is_new_user and message.from_user:
        from html import escape

        now_ist = datetime.now(timezone("Asia/Kolkata"))
        u_first = escape(message.from_user.first_name or "User")
        u_uname = f"@{message.from_user.username}" if getattr(message.from_user, "username", None) else "None"
        await send_log_channel_msg(
            f"👤 <b><u>#NewUser — 𝐍ᴇᴡ 𝐔sᴇʀ 𝐒ᴛᴀʀᴛᴇᴅ 𝐁ᴏᴛ</u></b>\n\n"
            f"┎ 👤 <b>𝐍ᴀᴍᴇ :</b> <a href='tg://user?id={userid}'>{u_first}</a>\n"
            f"┠ 🆔 <b>𝐔sᴇʀ 𝐈𝐃 :</b> <code>{userid}</code>\n"
            f"┠ 🏷️ <b>𝐔sᴇʀɴᴀᴍᴇ :</b> {u_uname}\n"
            f"┖ ⏰ <b>𝐓ɪᴍᴇ :</b> <code>{now_ist.strftime('%d-%b-%Y %I:%M:%S %p')} (IST)</code>"
        )

    cmd_parts = (message.text or "").split()
    action = "gensess" if (len(cmd_parts) > 1 and cmd_parts[1].lower() == "gensess") else "start"

    # First check Force Subscribe before opening /start or /gensession
    if not await enforce_force_sub(client, message, action=action):
        return

    if action == "gensess":
        await admin_vip.genPyroString(client, message)
        return
    reply_markup = build_home_menu(userid)

    await sendMessage(
        message,
        BotTheme("START_MSG"),
        reply_markup,
        photo="IMAGES",
    )


async def fsub_verify_cb(client, query):
    user_id = query.from_user.id
    data = query.data.split()
    target_uid = int(data[1]) if len(data) > 1 and data[1].lstrip("-").isdigit() else user_id
    action = data[2] if len(data) > 2 else "start"

    if user_id != target_uid:
        return await query.answer(
            "⚠️ Access Denied! This verification button is not for you.",
            show_alert=True,
        )

    unjoined = await get_unjoined_fsub_channels(user_id)
    if unjoined:
        await query.answer(
            "❌ You haven't joined all required channel(s) yet! Please join first and then click Verify.",
            show_alert=True,
        )
        msg, markup = build_fsub_Gate_view(query.from_user, unjoined, action=action)
        await editMessage(query.message, msg, markup)
        return

    await query.answer("✅ Verified Successfully! Welcome to the Bot!", show_alert=False)
    reply_markup = build_home_menu(user_id)
    await editMessage(
        query.message,
        BotTheme("START_MSG"),
        reply_markup,
        "IMAGES",
    )


async def restart(client, message):
    restart_message = await sendMessage(message, BotTheme("RESTARTING"))
    for interval in Interval:
        if interval:
            interval.cancel()
    Interval.clear()
    await sync_to_async(clean_all)
    procs = []
    if shwhich("pkill"):
        try:
            procs.append(await create_subprocess_exec("pkill", "-9", "-f", "ffmpeg"))
        except Exception:
            pass
    if procs:
        await gather(*(p.wait() for p in procs))
    if restart_message and not isinstance(restart_message, str):
        async with aiopen(".restartmsg", "w") as f:
            await f.write(f"{restart_message.chat.id}\n{restart_message.id}\n")
    await _stop_health_server()
    osexecl(executable, executable, "bot.py")


bot_state.restart_bot = restart


async def ping(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    start_time = int(round(time() * 1000))
    reply = await sendMessage(message, BotTheme("PING"))
    end_time = int(round(time() * 1000))
    await editMessage(reply, BotTheme("PING_VALUE", value=(end_time - start_time)))


async def log(_, message):
    if not await aiopath.isfile("log.txt"):
        await sendMessage(message, "⚠️ <b>Log file not found yet.</b>")
        return
    user_obj = message.from_user or message.sender_chat
    uid = user_obj.id if user_obj else message.chat.id
    buttons = ButtonMaker()
    buttons.ibutton("📑 Log Display", f"srbot {uid} logdisplay")
    await sendFile(message, "log.txt", buttons=buttons.build_menu(1))


async def bot_help(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    buttons = ButtonMaker()
    user_obj = message.from_user or message.sender_chat
    user_id = user_obj.id if user_obj else message.chat.id
    buttons.ibutton("⚡ 𝐁ᴀsɪᴄ 𝐂ᴏᴍᴍᴀɴᴅs", f"srbot {user_id} guide basic")
    buttons.ibutton("⚙️ 𝐔sᴇʀ 𝐒ᴇᴛᴛɪɴɢs", f"srbot {user_id} guide users")
    buttons.ibutton("🛠️ 𝐒ʏsᴛᴇᴍ & 𝐌ɪsᴄ", f"srbot {user_id} guide miscs")
    buttons.ibutton("👑 𝐀ᴅᴍɪɴ 𝐂ᴏᴍᴍᴀɴᴅs", f"srbot {user_id} guide admin")
    buttons.ibutton("🔙 𝐁ᴀᴄᴋ ᴛᴏ 𝐇ᴏᴍᴇ", f"srbot {user_id} home main", position="footer")
    buttons.ibutton("❌ 𝐂ʟᴏsᴇ", f"srbot {user_id} close", position="footer")
    await sendMessage(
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
        photo="IMAGES",
    )


async def restart_notification():
    if DATABASE_URL:
        await DbManger().db_load()

    now = datetime.now(timezone("Asia/Kolkata"))
    date_str = now.strftime("%d/%m/%y")
    time_str = now.strftime("%I:%M:%S %p")
    was_restarted = False

    if await aiopath.isfile(".restartmsg"):
        was_restarted = True
        try:
            with open(".restartmsg") as f:
                chat_id, msg_id = map(int, f)
            msg = BotTheme(
                "RESTART_SUCCESS",
                time=time_str,
                date=date_str,
            )
            await bot.edit_message_text(
                chat_id=chat_id,
                message_id=msg_id,
                text=msg,
            )
        except Exception as e:
            LOGGER.error(f"Restart message edit error: {e}")
        finally:
            if await aiopath.isfile(".restartmsg"):
                await aioremove(".restartmsg")

    # Send Deploy / Restart Notification to LOG_CHANNEL
    raw_log = config_dict.get("LOG_CHANNEL") or getattr(bot_state, "LOG_CHANNEL", "")
    if raw_log:
        try:
            log_chat_id = int(str(raw_log).split()[0].split(":")[0])
            try:
                await bot.get_chat(log_chat_id)
            except Exception:
                pass
            if bot_state.USER_SESSION_READY and bot_state.user:
                try:
                    await bot_state.user.get_chat(log_chat_id)
                except Exception:
                    pass

            header_title = (
                "🔄 <b><u>𝐁ᴏᴛ 𝐑ᴇsᴛᴀʀᴛᴇᴅ 𝐒ᴜᴄᴄᴇssғᴜʟʟʏ!</u></b>"
                if was_restarted
                else "🚀 <b><u>𝐁ᴏᴛ 𝐃ᴇᴘʟᴏʏᴇᴅ & 𝐎ɴʟɪɴᴇ!</u></b>"
            )
            sess_text = (
                "Active ✅ (4GB Upload)"
                if getattr(bot_state, "IS_PREMIUM_USER", False)
                else (
                    "Active ✅ (2GB Upload)"
                    if getattr(bot_state, "USER_SESSION_READY", False)
                    else "Bot Mode (2GB Max)"
                )
            )
            db_text = "Connected (MongoDB) ✅" if DATABASE_URL else "Local Memory"
            fast_text = "Enabled ⚡" if config_dict.get("FAST_DOWNLOAD", True) else "Standard"
            log_msg = (
                f"{header_title}\n\n"
                f"╭───────────────────⋗\n"
                f"├• 🤖 <b>𝐁ᴏᴛ :</b> @{bot_state.bot_name}\n"
                f"├• 📅 <b>𝐃ᴀᴛᴇ :</b> <code>{date_str}</code>\n"
                f"├• ⏰ <b>𝐓ɪᴍᴇ :</b> <code>{time_str} (IST)</code>\n"
                f"├• 🔐 <b>𝐒ᴇssɪᴏɴ :</b> <code>{sess_text}</code>\n"
                f"├• 🗄️ <b>𝐃ᴀᴛᴀʙᴀsᴇ :</b> <code>{db_text}</code>\n"
                f"├• ⚡ <b>𝐅ᴀsᴛ 𝐃𝐋 :</b> <code>{fast_text}</code>\n"
                f"╰───────────────────⋗\n\n"
                f"━✦❘༻ 𝐏𝐨ᴡᴇʀᴇᴅ 𝐁ʏ : 𝐒𝐒 𝐁ᴏᴛs ༺❘✦━"
            )
            btn = ButtonMaker()
            if bot_state.bot_name:
                btn.ubutton("🚀 𝐎ᴘᴇɴ 𝐁ᴏᴛ", f"https://t.me/{bot_state.bot_name}")
            await bot.send_message(
                chat_id=log_chat_id,
                text=log_msg,
                reply_markup=btn.build_menu(1) if bot_state.bot_name else None,
            )
            LOGGER.info(f"Log Channel Notification   : Sent to {log_chat_id} ✅")
        except Exception as e:
            LOGGER.warning(
                f"Log Channel Notification   : Could not send to {raw_log} ({e}) — Ensure Bot is Admin in LOG_CHANNEL!"
            )
    else:
        LOGGER.info("Log Channel Notification   : Skipped (LOG_CHANNEL not set)")


async def set_commands(client):
    user_commands = [
        BotCommand("start", "Start Bot & Open Home Menu"),
        BotCommand("dl", "Download & Save Restricted Post to Telegram"),
        BotCommand("gdrive", "Upload Restricted Post to Google Drive (VIP)"),
        BotCommand("usetting", "Personal Settings (Normal & Advance Settings)"),
        BotCommand("gensession", "Generate User Session String in Bot"),
        BotCommand("myplan", "Check Daily Quota & VIP Plan Status"),
        BotCommand("status", "View Active Tasks Progress"),
        BotCommand("cancel", "Cancel a Running Task"),
        BotCommand("stats", "View Bot & System Statistics"),
        BotCommand("ping", "Check Bot Response Speed"),
        BotCommand("help", "Detailed Command Help Guide"),
    ]
    admin_commands = user_commands + [
        BotCommand("bsetting", "Admin Bot Settings Control Panel"),
        BotCommand("vip", "Grant VIP Premium Plan to User (Admin)"),
        BotCommand("rmvip", "Remove VIP Premium Plan (Admin)"),
        BotCommand("vips", "List All Active VIP Users (Admin)"),
        BotCommand("resetquota", "Reset User Daily Free Quota (Admin)"),
        BotCommand("cancelall", "Cancel All Active Tasks (Admin)"),
        BotCommand("blacklist", "Ban / Blacklist a User (Admin)"),
        BotCommand("unblacklist", "Unban / Unblacklist a User (Admin)"),
        BotCommand("blacklisted", "View Blacklisted Users (Admin)"),
        BotCommand("addsudo", "Promote User to Sudo Admin (Owner)"),
        BotCommand("rmsudo", "Remove Sudo Admin (Owner)"),
        BotCommand("broadcast", "Broadcast Message to Bot Users (Owner)"),
        BotCommand("log", "Get Bot Runtime Log File (Admin)"),
        BotCommand("restart", "Restart Bot & Apply Config Updates"),
    ]
    try:
        from pyrogram.types import (
            BotCommandScopeAllGroupChats,
            BotCommandScopeAllPrivateChats,
            BotCommandScopeChat,
            BotCommandScopeDefault,
        )

        await client.set_bot_commands(user_commands, scope=BotCommandScopeDefault())
        await client.set_bot_commands(user_commands, scope=BotCommandScopeAllPrivateChats())
        await client.set_bot_commands(user_commands, scope=BotCommandScopeAllGroupChats())

        admin_ids = {bot_state.OWNER_ID}
        for uid, udata in bot_state.user_data.items():
            if isinstance(udata, dict) and udata.get("is_sudo"):
                admin_ids.add(uid)
        for aid in admin_ids:
            if aid:
                try:
                    await client.set_bot_commands(
                        admin_commands, scope=BotCommandScopeChat(chat_id=aid)
                    )
                except Exception:
                    pass
        LOGGER.info(
            f"Telegram Command Menu      : {len(user_commands)} User / {len(admin_commands)} Admin Commands Registered ✅"
        )
    except Exception as err:
        LOGGER.error(f"Failed to set bot commands: {err}")


@new_thread
async def stats(client, message):
    if not await enforce_force_sub(client, message, action="start"):
        return
    msg, btns = await get_stats(message)
    await sendMessage(message, msg, btns, photo="IMAGES")


async def main():
    LOGGER.info("============================================================")
    LOGGER.info("🚀 SS SAVE RESTRICTED CONTENT BOT — STARTING SERVICES")
    LOGGER.info("============================================================")
    await gather(
        sync_to_async(start_cleanup),
        settings.load_config(),
    )
    await _start_health_server()

    await bot.start()
    bot_state.bot_name = bot.me.username
    LOGGER.info(f"Primary Bot Client         : @{bot_state.bot_name} (Online ✅)")

    if IS_PREMIUM_USER and user:
        try:
            await user.start()
            bot_state.USER_SESSION_READY = True
            if getattr(user.me, "is_premium", False):
                bot_state.IS_PREMIUM_USER = True
                bot_state.MAX_SPLIT_SIZE = 4194304000
                LOGGER.info(
                    f"User Session Client        : @{user.me.username or user.me.id} (Premium 4GB Active ✅)"
                )
            else:
                bot_state.IS_PREMIUM_USER = False
                bot_state.MAX_SPLIT_SIZE = 2097152000
                LOGGER.info(
                    f"User Session Client        : @{user.me.username or user.me.id} (Standard 2GB Mode ✅)"
                )
        except Exception as e:
            LOGGER.error(f"User Session Client        : Failed to start ({e})")
            bot_state.USER_SESSION_READY = False
            bot_state.IS_PREMIUM_USER = False
            bot_state.MAX_SPLIT_SIZE = 2097152000
    else:
        LOGGER.info("User Session Client        : Not Configured (Standard 2GB Bot Mode)")

    for idx, extra_c in enumerate(list(EXTRA_BOT_CLIENTS), start=1):
        try:
            await extra_c.start()
            LOGGER.info(f"Extra Helper Bot #{idx}        : @{extra_c.me.username} (Online ✅)")
        except Exception as e:
            LOGGER.warning(f"Extra Helper Bot #{idx}        : Failed ({e})")
            EXTRA_BOT_CLIENTS.remove(extra_c)

    await gather(
        restart_notification(),
        set_commands(bot),
    )

    bot.add_handler(
        MessageHandler(
            start, filters=command(BotCommands.StartCommand) & ~CustomFilters.blacklisted
        )
    )
    bot.add_handler(
        CallbackQueryHandler(fsub_verify_cb, filters=regex(r"^fsub_verify"))
    )
    bot.add_handler(
        MessageHandler(
            log, filters=command(BotCommands.LogCommand) & CustomFilters.sudo
        )
    )
    bot.add_handler(
        MessageHandler(
            restart, filters=command(BotCommands.RestartCommand) & CustomFilters.sudo
        )
    )
    bot.add_handler(
        MessageHandler(
            ping,
            filters=command(BotCommands.PingCommand)
            & CustomFilters.authorized
            & ~CustomFilters.blacklisted,
        )
    )
    bot.add_handler(
        MessageHandler(
            bot_help,
            filters=command(BotCommands.HelpCommand)
            & CustomFilters.authorized
            & ~CustomFilters.blacklisted,
        )
    )
    bot.add_handler(
        MessageHandler(
            stats,
            filters=command(BotCommands.StatsCommand)
            & CustomFilters.authorized
            & ~CustomFilters.blacklisted,
        )
    )

    me = bot.me
    now = datetime.now(timezone("Asia/Kolkata"))
    time_str = now.strftime("%I:%M:%S %p")
    bot_full_name = (me.first_name or "SaveRestrict Bot")[:48]
    bot_uname = f"@{me.username}" if me.username else "N/A"
    tz_str = f"Asia/Kolkata ({now.strftime('%d-%b-%Y')} {time_str})"
    banner = (
        "\n"
        "╔════════════════════════════════════════════════════════════════════════╗\n"
        "║            ★ SS SAVE RESTRICTED CONTENT BOT v3.0 (PRO) ★               ║\n"
        "╠════════════════════════════════════════════════════════════════════════╣\n"
        f"║  • Bot Name       : {bot_full_name:<50} ║\n"
        f"║  • Username       : {bot_uname:<50} ║\n"
        f"║  • Bot ID         : {str(me.id):<50} ║\n"
        "║  • Bot Developer  : Ꞩᵾꞥīł Ꞩħⱥɍᵯⱥ ƻ.Ꝋ [🇳🇵]                              ║\n"
        f"║  • Telegram       : {'@SSBotsUpdates':<50} ║\n"
        f"║  • YouTube        : {'SunilWebTricks':<50} ║\n"
        f"║  • Support        : {'@Sunil_Sharma_2_0_Bot':<50} ║\n"
        f"║  • Timezone       : {tz_str:<50} ║\n"
        f"║  • Status         : {'ONLINE & READY TO SERVE':<50} ║\n"
        "╚════════════════════════════════════════════════════════════════════════╝\n"
    )
    print(banner, flush=True)
    LOGGER.info(f"Connected as @{me.username} ({me.id})")
    await idle()


if __name__ == "__main__":
    bot.loop.run_until_complete(main())
