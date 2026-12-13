#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from logging import getLogger, ERROR
from time import time
from os import (
    open as osopen,
    close as osclose,
    O_CREAT,
    O_WRONLY,
    pwrite,
    ftruncate,
    makedirs,
)
from os.path import dirname, exists as ospath_exists, getsize as ospath_getsize
import asyncio
import socket
from asyncio import (
    Lock,
    Event,
    gather,
    to_thread,
    ensure_future,
    create_task,
    wait,
    FIRST_COMPLETED,
    CancelledError,
    sleep,
)
from pyrogram import Client, raw, utils, StopTransmission
from pyrogram.crypto.aes import ctr256_decrypt
from pyrogram.errors import (
    AuthBytesInvalid,
    ChannelInvalid,
    FileMigrate,
    FileReferenceExpired,
    FileReferenceInvalid,
    FileTokenInvalid,
    FloodWait,
    PeerIdInvalid,
    RequestTokenInvalid,
    RPCError,
)
try:
    from pyrogram.errors import FloodPremiumWait
except ImportError:
    FloodPremiumWait = FloodWait
from pyrogram.file_id import FileId, FileType, ThumbnailSource
from pyrogram.session import Auth, Session
import config as bot_state

from config import (
    LOGGER,
    download_dict,
    download_dict_lock,
    bot,
    user,
    EXTRA_BOT_CLIENTS,
    LOG_CHANNEL,
    config_dict,
)
from helpers import (
    TelegramStatus,
    sendStatusMessage,
    sendMessage,
    limit_checker,
    stop_duplicate_check,
)

global_lock = Lock()
GLOBAL_GID = set()
getLogger("pyrogram").setLevel(ERROR)

_MEDIA_ATTRS = (
    "audio",
    "document",
    "photo",
    "sticker",
    "animation",
    "video",
    "voice",
    "video_note",
    "new_chat_photo",
)


def _extract_media(message):
    if not message:
        return None
    if message.media:
        m = getattr(message, message.media.value, None)
        if m is not None:
            return m
    for attr in _MEDIA_ATTRS:
        m = getattr(message, attr, None)
        if m is not None:
            return m
    return None


class MtprotoPool:
    """
    Dedicated Media DC Session Pool.
    Manages isolated MTProto media sessions per (client, dc_id) with automatic
    cross-DC authorization export/import and instant dead-socket replacement.
    """

    def __init__(self, clients):
        if isinstance(clients, dict):
            self._client_map = dict(clients)
            self._client_order = list(clients.keys())
        else:
            self._client_map = {i: c for i, c in enumerate(clients)}
            self._client_order = list(self._client_map.keys())
        self._sessions = {}
        self._locks = {}

    def _resolve_key(self, client_key):
        if client_key in self._client_map:
            return client_key
        if isinstance(client_key, int) and self._client_order:
            return self._client_order[client_key % len(self._client_order)]
        raise KeyError(f"Client key {client_key} not found")

    async def _get_auth_key(self, client, dc_id):
        test_mode = await client.storage.test_mode()
        main_dc = await client.storage.dc_id()
        if dc_id == main_dc:
            return await client.storage.auth_key(), False
        ak = await Auth(client, dc_id, test_mode).create()
        return ak, True

    async def get_session(self, client_key, dc_id, is_media=True):
        ck = self._resolve_key(client_key)
        cache_key = (ck, dc_id)
        s = self._sessions.get(cache_key)
        if s and s.is_started.is_set():
            return s
        if cache_key not in self._locks:
            self._locks[cache_key] = Lock()
        async with self._locks[cache_key]:
            s = self._sessions.get(cache_key)
            if s and s.is_started.is_set():
                return s
            if s:
                try:
                    await s.stop()
                except Exception:
                    pass
            client = self._client_map[ck]
            ak, is_cross = await self._get_auth_key(client, dc_id)
            s = Session(
                client, dc_id, ak, await client.storage.test_mode(), is_media=is_media
            )
            await s.start()
            if is_cross:
                try:
                    for attempt in range(6):
                        try:
                            e = await client.invoke(
                                raw.functions.auth.ExportAuthorization(dc_id=dc_id)
                            )
                            await s.invoke(
                                raw.functions.auth.ImportAuthorization(
                                    id=e.id, bytes=e.bytes
                                )
                            )
                            break
                        except AuthBytesInvalid:
                            await sleep(1)
                    else:
                        raise RuntimeError(
                            f"Auth export/import failed for DC {dc_id}"
                        )
                except BaseException:
                    try:
                        await s.stop()
                    except Exception:
                        pass
                    raise
            self._sessions[cache_key] = s
        return s

    async def drop_session(self, client_key, dc_id):
        ck = self._resolve_key(client_key)
        cache_key = (ck, dc_id)
        s = self._sessions.pop(cache_key, None)
        lock = self._locks.get(cache_key)
        if lock is not None and not lock.locked():
            self._locks.pop(cache_key, None)
        if s:
            try:
                await s.stop()
            except Exception:
                pass

    async def stop(self):
        for s in list(self._sessions.values()):
            try:
                await s.stop()
            except Exception:
                pass
        self._sessions.clear()
        self._locks.clear()


class TelegramDownloadHelper:

    def __init__(self, listener):
        self.name = ""
        self.__processed_bytes = 0
        self.__start_time = time()
        self.__listener = listener
        self.__client = bot
        self.__decrypter = None
        self.__id = ""
        self.__is_cancelled = False
        self.__cancel_event = Event()
        self.__active_tasks = []
        self.__active_pool = None
        self.__main_task = None
        self.__error_sent = False

    @property
    def speed(self):
        elapsed = time() - self.__start_time
        return self.__processed_bytes / elapsed if elapsed > 0 else 0

    @property
    def processed_bytes(self):
        return self.__processed_bytes

    async def __onDownloadStart(self, name, size, file_id):
        async with global_lock:
            GLOBAL_GID.add(file_id)
        self.name = name
        self.__id = file_id
        self.__start_time = time()
        async with download_dict_lock:
            download_dict[self.__listener.uid] = TelegramStatus(
                self,
                size,
                self.__listener.message,
                file_id[:12],
                "dl",
                self.__listener.upload_details,
            )
        await self.__listener.onDownloadStart()
        await sendStatusMessage(self.__listener.message)
        LOGGER.info(f"Download from Telegram: {name}")

    async def __onDownloadProgress(self, current, total):
        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
            self.__is_cancelled = True
            self.__cancel_event.set()
            try:
                if self.__client:
                    self.__client.stop_transmission()
            except Exception:
                pass
            raise StopTransmission
        self.__processed_bytes = current

    async def __onDownloadError(self, error):
        if self.__error_sent:
            return
        self.__error_sent = True
        async with global_lock:
            GLOBAL_GID.discard(self.__id)
        await self.__listener.onDownloadError(error)

    async def __onDownloadComplete(self):
        if self.__is_cancelled or self.__error_sent:
            return
        await self.__listener.onDownloadComplete()
        async with global_lock:
            GLOBAL_GID.discard(self.__id)

    def __available_sessions(self):
        """Distinct, already-connected Telegram sessions available for parallel MTProto GetFile."""
        sessions = []
        seen = set()
        current_user = bot_state.user or user
        for c in (self.__client, current_user, bot, *EXTRA_BOT_CLIENTS):
            if (
                c
                and not isinstance(c, str)
                and id(c) not in seen
                and getattr(c, "is_connected", False)
            ):
                sessions.append(c)
                seen.add(id(c))
        return sessions

    async def __copy_to_bin_channel(self, message):
        channel = config_dict.get("LOG_CHANNEL") or LOG_CHANNEL
        if not channel:
            return None
        try:
            channel = int(str(channel).split()[0].split(":")[0])
        except Exception:
            return None
        if channel == message.chat.id:
            return None
        try:
            return await self.__client.copy_message(
                chat_id=channel,
                from_chat_id=message.chat.id,
                message_id=message.id,
                disable_notification=True,
            )
        except Exception as e:
            LOGGER.warning(
                f"LOG_CHANNEL copy skipped ({e}); using sessions with direct chat access"
            )
            return None

    @staticmethod
    def __build_location(fid: FileId):
        ft = fid.file_type
        if ft == FileType.CHAT_PHOTO:
            if fid.chat_id > 0:
                peer = raw.types.InputPeerUser(
                    user_id=fid.chat_id, access_hash=fid.chat_access_hash
                )
            elif fid.chat_access_hash == 0:
                peer = raw.types.InputPeerChat(chat_id=-fid.chat_id)
            else:
                peer = raw.types.InputPeerChannel(
                    channel_id=utils.get_channel_id(fid.chat_id),
                    access_hash=fid.chat_access_hash,
                )
            return raw.types.InputPeerPhotoFileLocation(
                peer=peer,
                volume_id=fid.volume_id,
                local_id=fid.local_id,
                big=fid.thumbnail_source == ThumbnailSource.CHAT_PHOTO_BIG,
            )
        if ft in (FileType.PHOTO, FileType.THUMBNAIL):
            return raw.types.InputPhotoFileLocation(
                id=fid.media_id,
                access_hash=fid.access_hash,
                file_reference=fid.file_reference,
                thumb_size=fid.thumbnail_size,
            )
        return raw.types.InputDocumentFileLocation(
            id=fid.media_id,
            access_hash=fid.access_hash,
            file_reference=fid.file_reference,
            thumb_size=fid.thumbnail_size,
        )

    @staticmethod
    async def __pwrite_all(fd, data, offset):
        view = memoryview(data)
        total = len(view)
        written = 0
        while written < total:
            n = await to_thread(pwrite, fd, view[written:], offset + written)
            if n == 0:
                raise OSError(f"pwrite returned 0 at offset {offset + written}")
            written += n

    async def __fast_mtproto_download(self, message, path):
        """
        Direct Raw MTProto `upload.GetFile` Pipelined Downloader.
        - Bypasses Pyrogram's shared `media_sessions` and HTTP loopback server.
        - Connects directly to Telegram Media DCs via `MtprotoPool` with cross-DC Auth
          and CDN redirect (`GetCdnFile` + `ctr256_decrypt`) support.
        - Uses pipelined concurrent `GetFile` requests with a hard per-RPC timeout (25s).
        - Automatically drops and recreates stuck Media DC sockets (`force=True`) on timeout.
        - Automatically refreshes expired `file_reference` via `get_messages` mid-download.
        - Supports both single-session (`bot` or `user`) and multi-session (`bot` + `user` + `EXTRA_BOT_CLIENTS`).
        """
        media = _extract_media(message)
        if media is None or not getattr(media, "file_id", None):
            raise ValueError("Message has no valid file_id for MTProto download")

        file_size = getattr(media, "file_size", 0) or 0
        if file_size <= 0:
            raise ValueError("Media file_size is 0 or unknown")

        target_path = path
        if target_path.endswith("/"):
            file_name = getattr(media, "file_name", None) or f"{media.file_unique_id}"
            target_path = target_path + file_name

        parent_dir = dirname(target_path)
        if parent_dir:
            await to_thread(makedirs, parent_dir, exist_ok=True)

        # Resolve all available sessions that can access the message
        sessions = self.__available_sessions()
        bin_message = None
        if len(sessions) > 1:
            bin_message = await self.__copy_to_bin_channel(message)

        ref_sources = {}  # idx -> (client, chat_id, msg_id)
        clients_map = {}  # idx -> client
        fid_map = {}      # idx -> FileId

        for idx, c in enumerate(sessions):
            if c is self.__client:
                m_obj = bin_message or message
                m_media = _extract_media(m_obj)
                if m_media and getattr(m_media, "file_id", None):
                    clients_map[idx] = c
                    ref_sources[idx] = (c, m_obj.chat.id, m_obj.id)
                    fid_map[idx] = FileId.decode(m_media.file_id)
                continue

            # Try bin_message first, then original message chat
            candidates = []
            if bin_message:
                candidates.append((bin_message.chat.id, bin_message.id))
            if message and message.chat:
                candidates.append((message.chat.id, message.id))

            for chat_id, msg_id in candidates:
                try:
                    resolved = await asyncio.wait_for(
                        c.get_messages(chat_id, msg_id), timeout=15
                    )
                    r_media = _extract_media(resolved)
                    if r_media and getattr(r_media, "file_id", None):
                        clients_map[idx] = c
                        ref_sources[idx] = (c, chat_id, msg_id)
                        fid_map[idx] = FileId.decode(r_media.file_id)
                        break
                except Exception:
                    continue

        if not clients_map:
            if bin_message:
                try:
                    await self.__client.delete_messages(bin_message.chat.id, bin_message.id)
                except Exception:
                    pass
            raise RuntimeError("No Telegram client could resolve file_id for download")

        pool = MtprotoPool(clients_map)
        self.__active_pool = pool
        cdn_sessions = {}
        cdn_info = {}
        progress_lock = Lock()

        async def _fetch_ref(idx, force=False):
            if not force and idx in fid_map:
                return fid_map[idx]
            c, chat_id, msg_id = ref_sources[idx]
            for src_chat, src_mid in ((chat_id, msg_id), (message.chat.id, message.id)):
                try:
                    fresh_msg = await asyncio.wait_for(
                        c.get_messages(src_chat, src_mid), timeout=15
                    )
                    fresh_media = _extract_media(fresh_msg)
                    if fresh_media and getattr(fresh_media, "file_id", None):
                        fid_map[idx] = FileId.decode(fresh_media.file_id)
                        return fid_map[idx]
                except Exception as e:
                    LOGGER.warning(f"HypertgDL _fetch_ref failed for client {idx}: {e}")
            return fid_map[idx]

        async def _get_cdn_session(idx, cdn_dc):
            key = (idx, cdn_dc)
            s = cdn_sessions.get(key)
            if s and s.is_started.is_set():
                return s
            c = clients_map[idx]
            tm = await c.storage.test_mode()
            ak = await Auth(c, cdn_dc, tm).create()
            s = Session(c, cdn_dc, ak, tm, is_media=True, is_cdn=True)
            await s.start()
            cdn_sessions[key] = s
            return s

        async def _cdnpull(idx, c_info, off, csz):
            c = clients_map[idx]
            cdn_dc = c_info["cdn_dc"]
            file_token = c_info["file_token"]
            enc_key = c_info["key"]
            enc_iv = c_info["iv"]
            sess = await _get_cdn_session(idx, cdn_dc)
            for attempt in range(3):
                try:
                    r = await asyncio.wait_for(
                        sess.invoke(
                            raw.functions.upload.GetCdnFile(
                                file_token=file_token,
                                offset=off,
                                limit=csz,
                            ),
                            sleep_threshold=c.sleep_threshold,
                        ),
                        timeout=25,
                    )
                    if isinstance(r, raw.types.upload.CdnFile):
                        chunk = r.bytes
                        iv_mod = bytearray(enc_iv[:-4] + (off // 16).to_bytes(4, "big"))
                        return ctr256_decrypt(chunk, enc_key, iv_mod)
                    if isinstance(r, raw.types.upload.CdnFileReuploadNeeded):
                        try:
                            await asyncio.wait_for(
                                c.invoke(
                                    raw.functions.upload.ReuploadCdnFile(
                                        file_token=file_token,
                                        request_token=r.request_token,
                                    )
                                ),
                                timeout=20,
                            )
                        except Exception:
                            pass
                        await sleep(1)
                        continue
                    return None
                except (FloodWait, FloodPremiumWait) as e:
                    val = getattr(e, "value", 5)
                    await sleep(val + 1)
                except (FileTokenInvalid, RequestTokenInvalid):
                    cdn_info.pop(idx, None)
                    return None
                except (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError):
                    if attempt < 2:
                        try:
                            await sess.stop()
                        except Exception:
                            pass
                        cdn_sessions.pop((idx, cdn_dc), None)
                        sess = await _get_cdn_session(idx, cdn_dc)
                        await sleep(1)
            return None

        async def _do_req(sess, idx, dc_id, location, off, csz, attempt=0):
            c = clients_map[idx]
            try:
                r = await asyncio.wait_for(
                    sess.invoke(
                        raw.functions.upload.GetFile(
                            precise=True,
                            cdn_supported=True,
                            location=location,
                            offset=off,
                            limit=csz,
                        ),
                        sleep_threshold=c.sleep_threshold,
                    ),
                    timeout=25,
                )
                if isinstance(r, raw.types.upload.File):
                    return r.bytes, dc_id
                if isinstance(r, raw.types.upload.FileCdnRedirect):
                    return None, {
                        "cdn_dc": r.dc_id,
                        "file_token": r.file_token,
                        "key": r.encryption_key,
                        "iv": r.encryption_iv,
                    }
                raise ValueError(f"Unexpected response type: {type(r)}")
            except FileMigrate as e:
                new_dc = e.value if hasattr(e, "value") else int(str(e).split()[-1])
                if attempt < 3:
                    return None, new_dc
                raise
            except (FileReferenceExpired, FileReferenceInvalid):
                if attempt < 3:
                    return None, -1
                raise
            except (asyncio.TimeoutError, TimeoutError, ConnectionError, OSError, socket.timeout):
                if attempt < 3:
                    return None, -2
                raise
            except RPCError as rpc_err:
                if "FILE_REFERENCE" in str(rpc_err) and attempt < 3:
                    return None, -1
                raise

        CHUNK_SIZE = 1024 * 1024  # 1 MB aligned MTProto chunk (halves RPC & CPU overhead)
        MIN_WIN = 4
        INITIAL_WIN = 8
        MAX_WIN = 16

        async def _pipeline_fetch(idx, start, end, fd):
            fid = await _fetch_ref(idx)
            dc_id = fid.dc_id
            loc = self.__build_location(fid)
            sess = await pool.get_session(idx, dc_id, is_media=True)

            first_off = start - (start % CHUNK_SIZE)
            first_trim = start - first_off
            last_byte = end - 1

            window = INITIAL_WIN
            inflight = set()
            inflight_offsets = {}
            cur = first_off
            seq = 0
            ok_count = 0
            flood_count = 0
            pipe_timeouts = 0
            bot_down = False
            failed_offsets = set()

            async def _write_chunk(roff, chunk):
                if roff == first_off and roff + CHUNK_SIZE >= end:
                    trimmed = chunk[first_trim : last_byte - roff + 1]
                    await self.__pwrite_all(fd, trimmed, start)
                elif roff == first_off:
                    trimmed = chunk[first_trim:]
                    await self.__pwrite_all(fd, trimmed, start)
                elif roff + CHUNK_SIZE > end:
                    trimmed = chunk[: end - roff]
                    await self.__pwrite_all(fd, trimmed, roff)
                else:
                    trimmed = chunk
                    await self.__pwrite_all(fd, trimmed, roff)
                async with progress_lock:
                    self.__processed_bytes += len(trimmed)

            async def _req(off, s):
                nonlocal window, ok_count, flood_count, sess, dc_id, loc, pipe_timeouts, bot_down
                if bot_down or self.__is_cancelled or self.__cancel_event.is_set():
                    return s, off, b""

                for attempt in range(4):
                    if self.__is_cancelled or self.__cancel_event.is_set():
                        raise CancelledError
                    try:
                        c_info = cdn_info.get(idx)
                        if c_info:
                            chunk = await _cdnpull(idx, c_info, off, CHUNK_SIZE)
                            if chunk is not None:
                                pipe_timeouts = 0
                                return s, off, chunk

                        res_bytes, meta = await _do_req(
                            sess, idx, dc_id, loc, off, CHUNK_SIZE, attempt
                        )
                        if res_bytes is not None:
                            pipe_timeouts = 0
                            return s, off, res_bytes

                        if isinstance(meta, dict) and "cdn_dc" in meta:
                            cdn_info[idx] = meta
                            chunk = await _cdnpull(idx, meta, off, CHUNK_SIZE)
                            if chunk is not None:
                                pipe_timeouts = 0
                                return s, off, chunk
                            cdn_info.pop(idx, None)
                            await sleep(1)
                            continue

                        if meta == -1:
                            LOGGER.info(f"Refreshing expired file_reference for session #{idx} at offset {off}")
                            fid_new = await _fetch_ref(idx, force=True)
                            loc = self.__build_location(fid_new)
                            await sleep(1)
                            continue

                        if meta == -2:
                            pipe_timeouts += 1
                            window = max(MIN_WIN, window - 1)
                            LOGGER.warning(
                                f"Media DC{dc_id} timeout at offset {off} (attempt {attempt + 1}/4), "
                                f"replacing session for client #{idx}..."
                            )
                            await pool.drop_session(idx, dc_id)
                            await sleep(min(3, attempt + 1))
                            sess = await pool.get_session(idx, dc_id, is_media=True)
                            if pipe_timeouts >= 8:
                                bot_down = True
                                return s, off, b""
                            continue

                        if isinstance(meta, int) and meta > 0:
                            dc_id = meta
                            sess = await pool.get_session(idx, dc_id, is_media=True)
                            await sleep(1)
                            continue

                    except (FloodWait, FloodPremiumWait) as e:
                        flood_count += 1
                        val = getattr(e, "value", 5)
                        if val > 10 or flood_count >= 3:
                            window = max(MIN_WIN, window - max(1, window // 4))
                            ok_count = 0
                            flood_count = 0
                        LOGGER.warning(f"HypertgDL FloodWait {val}s on client #{idx} at offset {off}")
                        await sleep(val + 1)
                    except CancelledError:
                        raise
                    except Exception as e:
                        pipe_timeouts += 1
                        window = max(MIN_WIN, window - 1)
                        LOGGER.warning(
                            f"HypertgDL request error ({e}) at offset {off} (attempt {attempt + 1}/4)"
                        )
                        try:
                            await pool.drop_session(idx, dc_id)
                            await sleep(min(3, attempt + 1))
                            sess = await pool.get_session(idx, dc_id, is_media=True)
                        except Exception:
                            pass
                        if pipe_timeouts >= 8:
                            bot_down = True
                            return s, off, b""

                return s, off, b""

            try:
                while cur <= last_byte or inflight:
                    if self.__is_cancelled or self.__cancel_event.is_set() or getattr(self.__listener, "is_cancelled", False):
                        raise CancelledError

                    if bot_down:
                        while inflight:
                            done_set, inflight = await wait(inflight, return_when=FIRST_COMPLETED)
                            for f in done_set:
                                known_off = inflight_offsets.pop(f, None)
                                try:
                                    _, roff, chunk = f.result()
                                    if not chunk:
                                        failed_offsets.add(roff)
                                    else:
                                        await _write_chunk(roff, chunk)
                                except CancelledError:
                                    raise
                                except Exception:
                                    if known_off is not None:
                                        failed_offsets.add(known_off)
                        c = cur
                        while c <= last_byte:
                            failed_offsets.add(c)
                            c += CHUNK_SIZE
                        break

                    while len(inflight) < window and cur <= last_byte:
                        if self.__is_cancelled or self.__cancel_event.is_set():
                            raise CancelledError
                        f = ensure_future(_req(cur, seq))
                        inflight_offsets[f] = cur
                        inflight.add(f)
                        cur += CHUNK_SIZE
                        seq += 1

                    if not inflight:
                        break

                    done_set, inflight = await wait(inflight, return_when=FIRST_COMPLETED)
                    for f in done_set:
                        known_off = inflight_offsets.pop(f, None)
                        try:
                            _, roff, chunk = f.result()
                        except CancelledError:
                            raise
                        except Exception:
                            if known_off is not None:
                                failed_offsets.add(known_off)
                            continue
                        if not chunk:
                            failed_offsets.add(roff)
                            continue
                        ok_count += 1
                        if ok_count >= window:
                            window = min(window + 2, MAX_WIN)
                            ok_count = 0
                        await _write_chunk(roff, chunk)
            finally:
                for f in inflight:
                    if not f.done():
                        f.cancel()
                if inflight:
                    await gather(*inflight, return_exceptions=True)
                inflight.clear()
                inflight_offsets.clear()

            return failed_offsets

        async def _part_worker(idx, start, end):
            fd = await to_thread(osopen, target_path, O_WRONLY)
            try:
                return await _pipeline_fetch(idx, start, end, fd)
            finally:
                await to_thread(osclose, fd)

        client_keys = list(clients_map.keys())
        n_clients = len(client_keys)
        min_part_size = 2 * 1024 * 1024  # 2 MB minimum part split
        n_parts = (
            min(n_clients, max(1, file_size // min_part_size))
            if file_size >= min_part_size
            else 1
        )
        part_size = file_size // n_parts if n_parts > 0 else file_size
        ranges = [
            (i * part_size, file_size if i == n_parts - 1 else (i + 1) * part_size)
            for i in range(n_parts)
        ]
        assigns = [client_keys[i % n_clients] for i in range(n_parts)]

        LOGGER.info(
            f"[MTProto Engine] Starting download: {self.name} "
            f"({file_size} bytes) across {n_parts} session(s)"
        )

        self.__processed_bytes = 0
        self.__active_tasks = []

        try:
            # Pre-allocate file
            fd_init = await to_thread(osopen, target_path, O_WRONLY | O_CREAT)
            try:
                await to_thread(ftruncate, fd_init, file_size)
            finally:
                await to_thread(osclose, fd_init)

            # Warmup DC sessions concurrently
            first_dc = fid_map[assigns[0]].dc_id
            await gather(
                *[pool.get_session(ci, first_dc, is_media=True) for ci in set(assigns)],
                return_exceptions=True,
            )

            for i, (s_off, e_off) in enumerate(ranges):
                self.__active_tasks.append(
                    create_task(_part_worker(assigns[i], s_off, e_off))
                )

            results = await gather(*self.__active_tasks, return_exceptions=True)
            all_failed_offsets = set()
            bad_clients = set()

            for i, res in enumerate(results):
                if isinstance(res, CancelledError):
                    raise res
                if isinstance(res, BaseException):
                    LOGGER.warning(f"HypertgDL part {i} error: {res}")
                    bad_clients.add(assigns[i])
                    s_off, e_off = ranges[i]
                    first_aligned = s_off - (s_off % CHUNK_SIZE)
                    all_failed_offsets.update(range(first_aligned, e_off, CHUNK_SIZE))
                elif isinstance(res, set) and res:
                    all_failed_offsets.update(res)
                    bad_clients.add(assigns[i])

            # Retry any failed chunk offsets up to 4 rounds using healthy sessions
            retry_round = 0
            while all_failed_offsets and retry_round < 4:
                if self.__is_cancelled or self.__cancel_event.is_set():
                    raise CancelledError
                retry_round += 1
                LOGGER.info(
                    f"HypertgDL retrying {len(all_failed_offsets)} failed chunk(s) (round {retry_round}/4)..."
                )
                await sleep(2)
                healthy = [k for k in client_keys if k not in bad_clients] or client_keys
                chosen_idx = healthy[(retry_round - 1) % len(healthy)]
                await pool.drop_session(chosen_idx, fid_map[chosen_idx].dc_id)
                await _fetch_ref(chosen_idx, force=True)

                sorted_offs = sorted(all_failed_offsets)
                still_failed = set()
                group_start = sorted_offs[0]
                group_prev = sorted_offs[0]
                groups = []
                for off in sorted_offs[1:]:
                    if off == group_prev + CHUNK_SIZE:
                        group_prev = off
                    else:
                        groups.append((group_start, min(group_prev + CHUNK_SIZE, file_size)))
                        group_start = off
                        group_prev = off
                groups.append((group_start, min(group_prev + CHUNK_SIZE, file_size)))

                for g_start, g_end in groups:
                    rem = await _part_worker(chosen_idx, g_start, g_end)
                    if rem:
                        still_failed.update(rem)
                all_failed_offsets = still_failed

            if all_failed_offsets:
                raise RuntimeError(
                    f"HypertgDL: {len(all_failed_offsets)} chunks still failed after retries"
                )

            return target_path

        finally:
            self.__cancel_event.set()
            for t in self.__active_tasks:
                if not t.done():
                    t.cancel()
            if self.__active_tasks:
                await gather(*self.__active_tasks, return_exceptions=True)
            self.__active_tasks.clear()
            for s in list(cdn_sessions.values()):
                try:
                    await s.stop()
                except Exception:
                    pass
            cdn_sessions.clear()
            await pool.stop()
            self.__active_pool = None
            if bin_message:
                try:
                    await self.__client.delete_messages(bin_message.chat.id, bin_message.id)
                except Exception:
                    pass

    async def __reset_client_media_sessions(self, client):
        try:
            media_sessions = getattr(client, "media_sessions", None)
            if isinstance(media_sessions, dict) and media_sessions:
                for dc_id, sess in list(media_sessions.items()):
                    media_sessions.pop(dc_id, None)
                    try:
                        await sess.stop()
                    except Exception:
                        pass
        except Exception:
            pass

    async def __refresh_message(self, message):
        try:
            if self.__client and message and message.chat and message.id:
                fresh = await asyncio.wait_for(
                    self.__client.get_messages(message.chat.id, message.id), timeout=15
                )
                if fresh and _extract_media(fresh):
                    return fresh
        except Exception as e:
            LOGGER.warning(f"Could not refresh Telegram message: {e}")
        return message

    async def __resumable_stream_download(self, message, path):
        """
        Resilient chunk-by-chunk stream_media fallback with proper generator cleanup
        (`await stream_gen.aclose()`), automatic `media_sessions` reset on socket stall,
        `FileReferenceExpired` message refresh, and non-blocking `to_thread` disk writes.
        """
        media = _extract_media(message)
        if media is None:
            raise ValueError("Message has no downloadable media")

        file_size = getattr(media, "file_size", 0) or 0
        file_name = getattr(media, "file_name", "") or (
            f"{media.file_unique_id}.jpg" if getattr(message, "photo", None) else f"{media.file_unique_id}"
        )

        target_path = path
        if target_path.endswith("/"):
            target_path = target_path + file_name

        parent_dir = dirname(target_path)
        if parent_dir:
            await to_thread(makedirs, parent_dir, exist_ok=True)

        if file_size <= 0:
            return await self.__download_media_with_retries(message, target_path)

        CHUNK_SIZE = 1024 * 1024  # 1MB Pyrogram chunk
        bytes_written = 0
        current_chunk = 0

        if ospath_exists(target_path):
            existing_size = ospath_getsize(target_path)
            if 0 < existing_size < file_size:
                current_chunk = existing_size // CHUNK_SIZE
                bytes_written = current_chunk * CHUNK_SIZE

        self.__processed_bytes = bytes_written
        CHUNK_TIMEOUT = 45
        MAX_RETRIES = 10
        retries = MAX_RETRIES
        backoff = 2

        fd = await to_thread(osopen, target_path, O_CREAT | O_WRONLY)
        try:
            if bytes_written > 0:
                await to_thread(ftruncate, fd, bytes_written)
            else:
                await to_thread(ftruncate, fd, 0)

            while bytes_written < file_size and retries > 0:
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                    raise CancelledError("Cancelled by user!")

                stream_gen = None
                try:
                    stream_gen = self.__client.stream_media(message, offset=current_chunk)
                    while bytes_written < file_size:
                        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                            raise CancelledError("Cancelled by user!")

                        try:
                            chunk = await asyncio.wait_for(stream_gen.__anext__(), timeout=CHUNK_TIMEOUT)
                        except StopAsyncIteration:
                            break

                        if not chunk:
                            break

                        await self.__pwrite_all(fd, chunk, bytes_written)
                        bytes_written += len(chunk)
                        current_chunk += 1
                        self.__processed_bytes = bytes_written
                        retries = MAX_RETRIES
                        backoff = 2

                        if bytes_written >= file_size:
                            break

                except CancelledError:
                    raise
                except (FloodWait, FloodPremiumWait) as f_err:
                    wait_time = getattr(f_err, "value", 5) + 1
                    LOGGER.warning(f"[TG-Stream-Fallback] FloodWait: sleeping {wait_time}s")
                    await sleep(wait_time)
                except (FileReferenceExpired, FileReferenceInvalid) as ref_err:
                    retries -= 1
                    LOGGER.warning(f"[TG-Stream-Fallback] {ref_err} — refreshing message...")
                    message = await self.__refresh_message(message)
                    if retries <= 0:
                        raise
                    await sleep(1)
                except Exception as err:
                    if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                        raise CancelledError("Cancelled by user!")
                    retries -= 1
                    LOGGER.warning(
                        f"[TG-Stream-Fallback] Interrupted at {bytes_written}/{file_size} bytes ({err}). "
                        f"Resetting media session & resuming in {backoff}s ({retries} left)..."
                    )
                    if retries <= 0:
                        raise
                    await self.__reset_client_media_sessions(self.__client)
                    message = await self.__refresh_message(message)
                    bytes_written = current_chunk * CHUNK_SIZE
                    await to_thread(ftruncate, fd, bytes_written)
                    self.__processed_bytes = bytes_written
                    await sleep(backoff)
                    backoff = min(backoff * 1.5, 20)
                finally:
                    if stream_gen is not None:
                        try:
                            await stream_gen.aclose()
                        except Exception:
                            pass
        finally:
            await to_thread(osclose, fd)

        return target_path

    async def __download_media_with_retries(self, message, path):
        download = None
        retries = 5
        backoff = 3
        while retries > 0:
            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                raise CancelledError("Cancelled by user!")
            try:
                download = await message.download(
                    file_name=path, progress=self.__onDownloadProgress
                )
                break
            except (FloodWait, FloodPremiumWait) as f:
                await sleep(getattr(f, "value", 5) + 1)
            except (FileReferenceExpired, FileReferenceInvalid):
                message = await self.__refresh_message(message)
                retries -= 1
                if retries <= 0:
                    raise
            except Exception as dl_err:
                if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                    raise CancelledError("Cancelled by user!")
                retries -= 1
                if retries <= 0:
                    raise dl_err
                await self.__reset_client_media_sessions(self.__client)
                message = await self.__refresh_message(message)
                LOGGER.warning(
                    f"message.download failed ({dl_err}), retrying in {backoff}s ({retries} left)..."
                )
                await sleep(backoff)
                backoff = min(backoff * 1.5, 15)
        return download

    async def __download(self, message, path):
        bin_cleanup_id = getattr(message, "_bin_cleanup_id", None)
        try:
            download = None
            use_fast_tg = bool(config_dict.get("FAST_DOWNLOAD", True))
            if self.__client is None:
                from admin_vip import clean_session_string

                raw_sess = clean_session_string(getattr(message, "_raw_usess", ""))
                if not raw_sess:
                    stored_sess = self.__listener.user_dict.get("usess") or self.__listener.user_dict.get("user_string") or ""
                    cleaned_stored = clean_session_string(stored_sess) if isinstance(stored_sess, str) else ""
                    if cleaned_stored and len(cleaned_stored) > 100 and not cleaned_stored.startswith("gAAAAA"):
                        raw_sess = cleaned_stored
                    elif self.__decrypter is not None and stored_sess:
                        raw_sess = clean_session_string(
                            self.__decrypter.decrypt(
                                cleaned_stored.encode() if cleaned_stored else (stored_sess.encode() if isinstance(stored_sess, str) else stored_sess)
                            ).decode()
                        )
                from config import API_ID, API_HASH
                async with Client(
                    str(self.__listener.user_id),
                    api_id=API_ID,
                    api_hash=API_HASH,
                    session_string=raw_sess,
                    in_memory=True,
                    no_updates=True,
                    sleep_threshold=60,
                    max_concurrent_transmissions=100,
                ) as self.__client:
                    if use_fast_tg:
                        try:
                            download = await self.__fast_mtproto_download(message, path)
                        except (CancelledError, StopTransmission):
                            raise
                        except Exception as e:
                            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                                raise CancelledError("Cancelled by user!")
                            LOGGER.warning(
                                f"MTProto download fallback for user_sess ({e}), using stream/direct download"
                            )
                    if download is None:
                        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                            raise CancelledError("Cancelled by user!")
                        try:
                            download = await self.__resumable_stream_download(message, path)
                        except (CancelledError, StopTransmission):
                            raise
                        except Exception:
                            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                                raise CancelledError("Cancelled by user!")
                            download = await self.__download_media_with_retries(message, path)
            else:
                if use_fast_tg:
                    try:
                        download = await self.__fast_mtproto_download(message, path)
                    except (CancelledError, StopTransmission):
                        raise
                    except Exception as e:
                        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                            raise CancelledError("Cancelled by user!")
                        LOGGER.warning(
                            f"MTProto pipelined download fallback ({e}), switching to resilient stream/direct download..."
                        )
                if download is None:
                    if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                        raise CancelledError("Cancelled by user!")
                    try:
                        download = await self.__resumable_stream_download(message, path)
                    except (CancelledError, StopTransmission):
                        raise
                    except Exception as stream_err:
                        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                            raise CancelledError("Cancelled by user!")
                        LOGGER.warning(
                            f"Resumable stream fallback ({stream_err}), using native Pyrogram message.download..."
                        )
                        download = await self.__download_media_with_retries(message, path)

            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                await self.__onDownloadError("Stopped by user!")
                return
        except (CancelledError, StopTransmission):
            await self.__onDownloadError("Stopped by user!")
            return
        except Exception as e:
            if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
                await self.__onDownloadError("Stopped by user!")
                return
            LOGGER.error(f"TelegramDownloadError: {e}")
            await self.__onDownloadError(str(e))
            return
        finally:
            if bin_cleanup_id and config_dict.get("LOG_CHANNEL"):
                try:
                    _clean_ch = int(str(config_dict["LOG_CHANNEL"]).split()[0].split(":")[0])
                    await bot.delete_messages(_clean_ch, bin_cleanup_id)
                except Exception:
                    pass

        if self.__is_cancelled or getattr(self.__listener, "is_cancelled", False):
            await self.__onDownloadError("Stopped by user!")
            return
        if download is not None:
            await self.__onDownloadComplete()
        elif not self.__is_cancelled:
            await self.__onDownloadError("Internal Error occurred")

    async def add_download(self, message, path, filename, session, decrypter):
        self.__main_task = asyncio.current_task()
        current_user = bot_state.user or user
        if session == "user":
            self.__client = current_user
        elif session == "user_sess":
            self.__client = None
            self.__decrypter = decrypter
        elif (
            session in ("", "bot")
            and current_user
            and not isinstance(current_user, str)
            and getattr(current_user, "is_connected", False)
            and bot_state.IS_PREMIUM_USER
        ):
            try:
                log_ch = config_dict.get("LOG_CHANNEL")
                if self.__listener.isSuperGroup or getattr(message.chat, "username", None) or (log_ch and message.chat.id == int(str(log_ch).split()[0].split(":")[0])):
                    u_msg = await asyncio.wait_for(
                        current_user.get_messages(message.chat.id, message.id), timeout=15
                    )
                    if u_msg and _extract_media(u_msg):
                        self.__client = current_user
                        message = u_msg
                        LOGGER.info("Using Premium User Client for high-speed Telegram download")
            except (PeerIdInvalid, ChannelInvalid, Exception):
                self.__client = bot

        media = _extract_media(message)

        if media is not None:
            async with global_lock:
                download = media.file_unique_id not in GLOBAL_GID

            if download:
                if not filename:
                    name = getattr(media, "file_name", None)
                    if not name or name == "None":
                        if getattr(message, "photo", None):
                            name = f"{media.file_unique_id}.jpg"
                        elif getattr(message, "audio", None):
                            name = f"{media.file_unique_id}.mp3"
                        elif getattr(message, "voice", None):
                            name = f"{media.file_unique_id}.ogg"
                        elif getattr(message, "video", None):
                            name = f"{media.file_unique_id}.mp4"
                        elif getattr(message, "video_note", None):
                            name = f"{media.file_unique_id}.mp4"
                        elif getattr(message, "sticker", None):
                            if getattr(media, "is_animated", False):
                                name = f"{media.file_unique_id}.tgs"
                            elif getattr(media, "is_video", False):
                                name = f"{media.file_unique_id}.webm"
                            else:
                                name = f"{media.file_unique_id}.webp"
                        elif hasattr(media, "mime_type") and media.mime_type:
                            from mimetypes import guess_extension
                            ext = guess_extension(media.mime_type) or ""
                            name = f"{media.file_unique_id}{ext}"
                        else:
                            name = f"{media.file_unique_id}"
                    elif "/" in name:
                        name = name.rsplit("/", 1)[-1]
                else:
                    name = filename
                from media_tools import decode_url_filename

                name = decode_url_filename(name)
                path = path + name if path.endswith("/") else f"{path}/{name}"
                size = getattr(media, "file_size", 0) or 0
                gid = media.file_unique_id

                msg, button = await stop_duplicate_check(name, self.__listener)
                if msg:
                    await sendMessage(self.__listener.message, msg, button)
                    return
                if limit_exceeded := await limit_checker(size, self.__listener):
                    await sendMessage(self.__listener.message, limit_exceeded)
                    return
                await self.__onDownloadStart(name, size, gid)
                await self.__download(message, path)
            else:
                await self.__onDownloadError("File already being downloaded!")
        else:
            await self.__onDownloadError("No valid media type in the replied message")

    async def cancel_download(self):
        self.__is_cancelled = True
        if self.__listener is not None:
            self.__listener.is_cancelled = True
        self.__cancel_event.set()
        LOGGER.info(
            f"Cancelling download via User: [ Name: {self.name} ID: {self.__id} ]"
        )
        for t in list(self.__active_tasks):
            if not t.done():
                t.cancel()
        if self.__active_pool is not None:
            try:
                await self.__active_pool.stop()
            except Exception:
                pass
        try:
            if self.__client:
                self.__client.stop_transmission()
                await self.__reset_client_media_sessions(self.__client)
        except Exception:
            pass
        if (
            self.__main_task is not None
            and not self.__main_task.done()
            and self.__main_task is not asyncio.current_task()
        ):
            self.__main_task.cancel()
        await self.__onDownloadError("Stopped by user!")
