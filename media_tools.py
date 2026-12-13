#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from asyncio import create_subprocess_exec, gather
from asyncio.subprocess import PIPE
from hashlib import md5
from html import escape
from json import loads as jsonloads
from math import ceil
from os import makedirs as osmakedirs, path as ospath, walk
from re import (
    I,
    compile as re_compile,
    escape as re_escape,
    findall as re_findall,
    search as re_search,
    sub as re_sub,
)
from shutil import rmtree
from time import strftime, time

from aiofiles.os import (
    makedirs,
    mkdir,
    path as aiopath,
    remove as aioremove,
    rename as aiorename,
)
from aioshutil import rmtree as aiormtree
from langcodes import Language
from magic import Magic
from PIL import Image

import config as bot_state
from config import DOWNLOAD_DIR, LOGGER, MAX_SPLIT_SIZE, config_dict, user_data


# ============================================================================
# 1. FILE & DISK UTILITIES
# ============================================================================


async def clean_download(path):
    if await aiopath.exists(path):
        LOGGER.info(f"Cleaning Download: {path}")
        try:
            await aiormtree(path)
        except Exception:
            pass


def start_cleanup():
    try:
        rmtree(DOWNLOAD_DIR)
    except Exception:
        pass
    try:
        osmakedirs(DOWNLOAD_DIR, exist_ok=True)
    except OSError:
        fallback_dir = f"{ospath.abspath('.')}/downloads/"
        osmakedirs(fallback_dir, exist_ok=True)
        bot_state.DOWNLOAD_DIR = fallback_dir


def clean_all():
    try:
        rmtree(DOWNLOAD_DIR)
    except Exception:
        pass


async def get_path_size(path):
    if await aiopath.isfile(path):
        return await aiopath.getsize(path)
    total_size = 0
    for root, _, files in walk(path):
        for f in files:
            abs_path = ospath.join(root, f)
            total_size += await aiopath.getsize(abs_path)
    return total_size


def get_mime_type(file_path):
    mime = Magic(mime=True)
    mime_type = mime.from_file(file_path)
    mime_type = mime_type or "text/plain"
    return mime_type


def _concat_parts_sync(part_paths, out_path):
    with open(out_path, "wb") as out_f:
        for p in part_paths:
            with open(p, "rb") as in_f:
                while chunk := in_f.read(1024 * 1024):
                    out_f.write(chunk)


async def join_files(path):
    from helpers import sync_to_async

    files = walk(path)
    results = []
    for dirpath, _, filenames in files:
        for filename in filenames:
            if re_search(r"\.0+1$", filename) and await aiopath.isfile(
                ospath.join(dirpath, filename)
            ):
                final_name = filename.rsplit(".", 1)[0]
                part_files = sorted(
                    f
                    for f in filenames
                    if re_search(rf"^{re_escape(final_name)}\.0+\d+$", f)
                )
                part_paths = [
                    ospath.join(dirpath, f)
                    for f in part_files
                    if await aiopath.isfile(ospath.join(dirpath, f))
                ]
                out_path = ospath.join(dirpath, final_name)
                try:
                    await sync_to_async(_concat_parts_sync, part_paths, out_path)
                    results.append(final_name)
                except Exception as err:
                    LOGGER.error(f"Failed to join {final_name}: {err}")
                for p in part_paths:
                    try:
                        await aioremove(p)
                    except Exception:
                        pass
    if results:
        LOGGER.info("Join Completed!")


async def split_file(
    path,
    size,
    file_,
    dirpath,
    split_size,
    listener,
    start_time=0,
    i=1,
    inLoop=False,
    multi_streams=True,
):
    if listener.suproc == "cancelled" or (
        listener.suproc is not None and listener.suproc.returncode == -9
    ):
        return False
    max_split_size = getattr(bot_state, "MAX_SPLIT_SIZE", MAX_SPLIT_SIZE)
    user_obj = listener.message.from_user or listener.message.sender_chat
    uid = user_obj.id if user_obj else listener.message.chat.id
    user_dict = user_data.get(uid, {})
    if "media_split" in user_dict:
        raw_ms = user_dict["media_split"]
        media_split = (
            raw_ms
            if isinstance(raw_ms, bool)
            else str(raw_ms).strip().lower() in ("true", "1", "yes", "on", "ffmpeg")
        )
    else:
        raw_ms = config_dict.get("SMART_VIDEO_SPLIT", True)
        media_split = (
            raw_ms
            if isinstance(raw_ms, bool)
            else str(raw_ms).strip().lower() in ("true", "1", "yes", "on", "ffmpeg")
        )
    if "equal_splits" in user_dict:
        raw_es = user_dict["equal_splits"]
        equal_splits = (
            raw_es
            if isinstance(raw_es, bool)
            else str(raw_es).strip().lower() in ("true", "1", "yes", "on")
        )
    else:
        equal_splits = False
    parts = ceil(size / split_size)
    if equal_splits and not inLoop:
        split_size = ((size + parts - 1) // parts) + 1000
    is_vid, is_aud, _ = await get_document_type(path)
    if media_split and (is_vid or is_aud):
        duration = (await get_media_info(path))[0]
        base_name, extension = ospath.splitext(file_)
        split_size = max(1048576, split_size - 5000000)
        while i <= parts or start_time < duration - 4:
            parted_name = f"{base_name}.part{i:03d}{extension}"
            out_path = ospath.join(dirpath, parted_name)
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-ss",
                str(start_time),
                "-i",
                path,
                "-fs",
                str(split_size),
                "-map",
                "0",
                "-map_chapters",
                "-1",
                "-async",
                "1",
                "-strict",
                "-2",
                "-c",
                "copy",
                out_path,
            ]
            if not multi_streams:
                del cmd[10]
                del cmd[10]
            if listener.suproc == "cancelled" or (
                listener.suproc is not None and listener.suproc.returncode == -9
            ):
                return False
            listener.suproc = await create_subprocess_exec(*cmd, stderr=PIPE)
            code = await listener.suproc.wait()
            if code == -9:
                return False
            elif code != 0:
                err = (await listener.suproc.stderr.read()).decode().strip()
                try:
                    await aioremove(out_path)
                except Exception:
                    pass
                if multi_streams:
                    LOGGER.warning(
                        f"{err}. Retrying without multiple streams! Path: {path}"
                    )
                    return await split_file(
                        path,
                        size,
                        file_,
                        dirpath,
                        split_size,
                        listener,
                        start_time,
                        i,
                        True,
                        False,
                    )
                else:
                    LOGGER.warning(
                        f"{err}. Unable to split this video, if it's size less than {max_split_size} will be uploaded as it is. Path: {path}"
                    )
                    return "errored"
            out_size = await aiopath.getsize(out_path)
            if out_size > max_split_size:
                dif = out_size - max_split_size
                split_size -= dif + 5000000
                await aioremove(out_path)
                if split_size <= 0:
                    LOGGER.warning(
                        f"Unable to reduce split size further for {path}; aborting video split."
                    )
                    return "errored"
                return await split_file(
                    path,
                    size,
                    file_,
                    dirpath,
                    split_size,
                    listener,
                    start_time,
                    i,
                    True,
                )
            lpd = (await get_media_info(out_path))[0]
            if lpd == 0:
                LOGGER.error(
                    f"Something went wrong while splitting, mostly file is corrupted. Path: {path}"
                )
                break
            elif duration == lpd:
                LOGGER.warning(
                    f"This file has been splitted with default stream and audio, so you will only see one part with less size from actual size because it doesn't have all streams and audios. This happens mostly with MKV videos. Path: {path}"
                )
                break
            elif lpd <= 3:
                await aioremove(out_path)
                break
            start_time += lpd - 3
            i += 1
    else:
        out_path = ospath.join(dirpath, f"{file_}.")
        listener.suproc = await create_subprocess_exec(
            "split",
            "--numeric-suffixes=1",
            "--suffix-length=3",
            f"--bytes={split_size}",
            path,
            out_path,
            stderr=PIPE,
        )
        code = await listener.suproc.wait()
        if code == -9:
            return False
        elif code != 0:
            err = (await listener.suproc.stderr.read()).decode().strip()
            LOGGER.error(err)
    return True


# ============================================================================
# 2. FAST VIDEO / AUDIO METADATA & ATTACHMENT INJECTION
# ============================================================================

_VIDEO_EXTS = (
    ".mkv",
    ".mp4",
    ".avi",
    ".mov",
    ".webm",
    ".flv",
    ".m4v",
    ".ts",
    ".m2ts",
    ".wmv",
    ".mpg",
    ".mpeg",
    ".3gp",
    ".ogv",
)

_AUDIO_EXTS = (
    ".mp3",
    ".m4a",
    ".flac",
    ".ogg",
    ".opus",
    ".wav",
    ".aac",
    ".wma",
)


def parse_user_metadata(raw_meta: str) -> dict:
    meta = {
        "title": "",
        "author": "",
        "comment": "",
        "video": "",
        "audio": "",
        "subtitle": "",
        "encoded_by": "",
    }
    if not raw_meta or not str(raw_meta).strip():
        return meta

    text = str(raw_meta).strip()
    if "|" not in text and ":" not in text and "=" not in text:
        meta["title"] = text
        meta["video"] = text
        meta["audio"] = text
        meta["subtitle"] = text
        meta["encoded_by"] = text
        return meta

    parts = [p.strip() for p in re_split_pipes(text) if p.strip()]
    key_map = {
        "title": "title",
        "name": "title",
        "author": "author",
        "artist": "author",
        "comment": "comment",
        "description": "comment",
        "video": "video",
        "v": "video",
        "audio": "audio",
        "a": "audio",
        "subtitle": "subtitle",
        "sub": "subtitle",
        "s": "subtitle",
        "encoded_by": "encoded_by",
        "encoder": "encoded_by",
    }

    has_kv = False
    for part in parts:
        sep = ":" if ":" in part else ("=" if "=" in part else None)
        if sep:
            k, v = part.split(sep, 1)
            k_clean = k.strip().lower().replace(" ", "_")
            v_clean = v.strip()
            if k_clean in key_map and v_clean:
                meta[key_map[k_clean]] = v_clean
                has_kv = True

    if not has_kv:
        meta["title"] = text
        meta["video"] = text
        meta["audio"] = text
        meta["subtitle"] = text
        meta["encoded_by"] = text
    else:
        default_val = (
            meta["title"] or meta["video"] or meta["audio"] or meta["subtitle"]
        )
        if default_val:
            if not meta["title"]:
                meta["title"] = default_val
            if not meta["video"]:
                meta["video"] = default_val
            if not meta["audio"]:
                meta["audio"] = default_val
            if not meta["subtitle"]:
                meta["subtitle"] = default_val
            if not meta["encoded_by"]:
                meta["encoded_by"] = meta["author"] or default_val

    return meta


def re_split_pipes(text: str):
    out = []
    for line in text.splitlines():
        out.extend(line.split("|"))
    return out


async def _probe_stream_counts(file_path: str):
    from helpers import cmd_exec

    cmd = [
        "ffprobe",
        "-hide_banner",
        "-loglevel",
        "error",
        "-print_format",
        "json",
        "-show_streams",
        file_path,
    ]
    stdout, _, rc = await cmd_exec(cmd)
    if rc != 0 or not stdout:
        return 1, 1, 1
    try:
        streams = jsonloads(stdout).get("streams", [])
        v_cnt = sum(1 for s in streams if s.get("codec_type") == "video")
        a_cnt = sum(1 for s in streams if s.get("codec_type") == "audio")
        s_cnt = sum(1 for s in streams if s.get("codec_type") == "subtitle")
        return v_cnt, a_cnt, s_cnt
    except Exception:
        return 1, 1, 1


async def _apply_mkvpropedit_fast(
    file_path: str, meta: dict, attach_path: str = None
) -> bool:
    from helpers import cmd_exec

    v_cnt, a_cnt, s_cnt = await _probe_stream_counts(file_path)
    cmd = ["mkvpropedit", file_path]

    if meta.get("title"):
        cmd.extend(["--edit", "info", "--set", f"title={meta['title']}"])

    if meta.get("video"):
        for idx in range(1, max(1, v_cnt) + 1):
            cmd.extend(
                ["--edit", f"track:v{idx}", "--set", f"name={meta['video']}"]
            )

    if meta.get("audio"):
        for idx in range(1, max(1, a_cnt) + 1):
            cmd.extend(
                ["--edit", f"track:a{idx}", "--set", f"name={meta['audio']}"]
            )

    if meta.get("subtitle"):
        for idx in range(1, max(1, s_cnt) + 1):
            cmd.extend(
                ["--edit", f"track:s{idx}", "--set", f"name={meta['subtitle']}"]
            )

    if attach_path and await aiopath.exists(attach_path):
        ext = ospath.splitext(attach_path)[1].lower()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        cover_ext = ".png" if ext == ".png" else ".jpg"
        for cname in (f"cover{cover_ext}", f"small_cover{cover_ext}"):
            cmd.extend(
                [
                    "--attachment-name",
                    cname,
                    "--attachment-mime-type",
                    mime,
                    "--add-attachment",
                    attach_path,
                ]
            )

    if len(cmd) <= 2:
        return True

    _, stderr, rc = await cmd_exec(cmd)
    if rc == 0:
        LOGGER.info(f"[FastMetadata] mkvpropedit in-place success: {file_path}")
        return True
    LOGGER.warning(
        f"[FastMetadata] mkvpropedit fallback triggered ({stderr.strip()}): {file_path}"
    )
    return False


async def apply_fast_metadata_and_Attach(
    file_path: str,
    raw_meta: str = "",
    attach_path: str = None,
    listener=None,
) -> bool:
    if not await aiopath.isfile(file_path):
        return False

    ext = ospath.splitext(file_path)[1].lower()
    if ext not in _VIDEO_EXTS and ext not in _AUDIO_EXTS:
        return False

    has_meta = bool(raw_meta and str(raw_meta).strip())
    has_attach = bool(attach_path and await aiopath.exists(attach_path))
    if not has_meta and not has_attach:
        return False

    meta = parse_user_metadata(raw_meta) if has_meta else {}

    if ext == ".mkv":
        try:
            ok = await _apply_mkvpropedit_fast(file_path, meta, attach_path)
            if ok:
                return True
        except Exception as e:
            LOGGER.warning(f"[FastMetadata] mkvpropedit error: {e}")

    base_dir, fname = ospath.split(file_path)
    name_part, ext_part = ospath.splitext(fname)
    temp_out = ospath.join(base_dir, f"{name_part}.fastmeta_tmp{ext_part}")

    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        file_path,
    ]

    attach_added = False
    if has_attach and ext in (".mp4", ".m4v", ".mov", ".mkv", ".mp3", ".flac", ".m4a"):
        if ext == ".mkv":
            ext_a = ospath.splitext(attach_path)[1].lower()
            mime = "image/png" if ext_a == ".png" else "image/jpeg"
            cmd.extend(
                [
                    "-attach",
                    attach_path,
                    "-metadata:s:t:0",
                    f"mimetype={mime}",
                    "-metadata:s:t:0",
                    "filename=cover.jpg",
                ]
            )
            cmd.extend(["-map", "0", "-c", "copy"])
        else:
            disp_stream = "v:0" if ext in _AUDIO_EXTS else "v:1"
            cmd.extend(
                [
                    "-i",
                    attach_path,
                    "-map",
                    "0",
                    "-map",
                    "1:v:0",
                    "-c",
                    "copy",
                    f"-disposition:{disp_stream}",
                    "attached_pic",
                ]
            )
        attach_added = True
    else:
        cmd.extend(["-map", "0", "-c", "copy"])

    if has_meta:
        if meta.get("title"):
            cmd.extend(["-metadata", f"title={meta['title']}"])
        if meta.get("author"):
            cmd.extend(["-metadata", f"artist={meta['author']}"])
            cmd.extend(["-metadata", f"author={meta['author']}"])
        if meta.get("comment"):
            cmd.extend(["-metadata", f"comment={meta['comment']}"])
        if meta.get("encoded_by"):
            cmd.extend(["-metadata", f"encoded_by={meta['encoded_by']}"])
            cmd.extend(["-metadata", f"encoder={meta['encoded_by']}"])
        if meta.get("video"):
            cmd.extend(["-metadata:s:v", f"title={meta['video']}"])
        if meta.get("audio"):
            cmd.extend(["-metadata:s:a", f"title={meta['audio']}"])
        if meta.get("subtitle"):
            cmd.extend(["-metadata:s:s", f"title={meta['subtitle']}"])

    if ext in (".mp4", ".m4v", ".mov"):
        cmd.extend(["-movflags", "+faststart"])

    cmd.append(temp_out)

    try:
        proc = await create_subprocess_exec(*cmd, stdout=PIPE, stderr=PIPE)
        if listener is not None:
            listener.suproc = proc
        _, stderr = await proc.communicate()
        if proc.returncode == 0 and await aiopath.exists(temp_out):
            await aioremove(file_path)
            await aiorename(temp_out, file_path)
            LOGGER.info(f"[FastMetadata] FFmpeg stream-copy success: {file_path}")
            return True
        else:
            err_msg = stderr.decode(errors="ignore").strip()
            LOGGER.warning(
                f"[FastMetadata] FFmpeg failed ({err_msg}), retrying metadata-only..."
            )
            if await aiopath.exists(temp_out):
                await aioremove(temp_out)

            if attach_added and has_meta:
                cmd_retry = [
                    "ffmpeg",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-y",
                    "-i",
                    file_path,
                    "-map",
                    "0",
                    "-c",
                    "copy",
                ]
                if meta.get("title"):
                    cmd_retry.extend(["-metadata", f"title={meta['title']}"])
                if meta.get("video"):
                    cmd_retry.extend(["-metadata:s:v", f"title={meta['video']}"])
                if meta.get("audio"):
                    cmd_retry.extend(["-metadata:s:a", f"title={meta['audio']}"])
                if meta.get("subtitle"):
                    cmd_retry.extend(["-metadata:s:s", f"title={meta['subtitle']}"])
                cmd_retry.append(temp_out)
                proc2 = await create_subprocess_exec(
                    *cmd_retry, stdout=PIPE, stderr=PIPE
                )
                await proc2.communicate()
                if proc2.returncode == 0 and await aiopath.exists(temp_out):
                    await aioremove(file_path)
                    await aiorename(temp_out, file_path)
                    return True
                if await aiopath.exists(temp_out):
                    await aioremove(temp_out)
    except Exception as e:
        LOGGER.error(f"[FastMetadata] Exception processing {file_path}: {e}")
        if await aiopath.exists(temp_out):
            try:
                await aioremove(temp_out)
            except Exception:
                pass
    return False


async def process_directory_metadata(
    target_path: str,
    raw_meta: str = "",
    attach_path: str = None,
    listener=None,
):
    has_meta = bool(raw_meta and str(raw_meta).strip())
    has_attach = bool(attach_path and await aiopath.exists(attach_path))
    if not has_meta and not has_attach:
        return

    if await aiopath.isfile(target_path):
        await apply_fast_metadata_and_Attach(
            target_path, raw_meta, attach_path, listener
        )
        return

    for dirpath, _, files in walk(target_path):
        for file_ in sorted(files):
            if listener and getattr(listener, "suproc", None) == "cancelled":
                return
            fpath = ospath.join(dirpath, file_)
            ext = ospath.splitext(file_)[1].lower()
            if ext in _VIDEO_EXTS or ext in _AUDIO_EXTS:
                await apply_fast_metadata_and_Attach(
                    fpath, raw_meta, attach_path, listener
                )


# ============================================================================
# 3. MEDIA INFO, THUMBNAILS, AUTO-RENAME & CAPTION FORMATTER
# ============================================================================


async def get_media_info(path):
    from helpers import cmd_exec

    try:
        result = await cmd_exec(
            [
                "ffprobe",
                "-hide_banner",
                "-loglevel",
                "error",
                "-print_format",
                "json",
                "-show_format",
                "-show_streams",
                path,
            ]
        )
        if res := result[1]:
            LOGGER.warning(f"Get Media Info: {res}")
    except Exception as e:
        LOGGER.error(f"Get Media Info: {e}. Mostly File not found!")
        return 0, None, None
    if result[0] and result[2] == 0:
        ffresult = jsonloads(result[0])
        fields = ffresult.get("format")
        duration = 0
        artist = None
        title = None
        if fields:
            duration = round(float(fields.get("duration", 0)))
            tags = fields.get("tags", {})
            artist = tags.get("artist") or tags.get("ARTIST") or tags.get("Artist")
            title = tags.get("title") or tags.get("TITLE") or tags.get("Title")
        if duration == 0:
            for stream in ffresult.get("streams", []):
                s_dur = stream.get("duration")
                if s_dur:
                    try:
                        duration = round(float(s_dur))
                        if duration > 0:
                            break
                    except Exception:
                        pass
                s_tags = stream.get("tags", {})
                for dur_key in ("DURATION", "duration"):
                    if dur_key in s_tags:
                        try:
                            parts = str(s_tags[dur_key]).split(":")
                            if len(parts) == 3:
                                duration = round(
                                    int(parts[0]) * 3600
                                    + int(parts[1]) * 60
                                    + float(parts[2])
                                )
                                if duration > 0:
                                    break
                        except Exception:
                            pass
                if duration > 0:
                    break
        return duration, artist, title
    return 0, None, None


async def get_video_resolution(path):
    from helpers import cmd_exec

    try:
        result = await cmd_exec(
            [
                "ffprobe",
                "-hide_banner",
                "-loglevel",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height",
                "-of",
                "json",
                path,
            ]
        )
        if result[0] and result[2] == 0:
            streams = jsonloads(result[0]).get("streams", [])
            if streams:
                w = int(streams[0].get("width", 0))
                h = int(streams[0].get("height", 0))
                if w > 0 and h > 0:
                    return w, h
    except Exception as e:
        LOGGER.warning(f"Get Video Resolution: {e}")
    return None, None


async def get_document_type(path):
    from helpers import sync_to_async, cmd_exec

    is_video, is_audio, is_image = False, False, False
    if path.endswith((".parquet", ".spl")):
        return is_video, is_audio, is_image
    mime_type = await sync_to_async(get_mime_type, path)
    if mime_type.startswith("audio"):
        return False, True, False
    if mime_type.startswith("image"):
        return False, False, True
    if not mime_type.startswith("video") and not mime_type.endswith("octet-stream"):
        return is_video, is_audio, is_image
    try:
        result = await cmd_exec(
            [
                "ffprobe",
                "-hide_banner",
                "-loglevel",
                "error",
                "-print_format",
                "json",
                "-show_streams",
                path,
            ]
        )
        if res := result[1]:
            LOGGER.warning(f"Get Document Type: {res}")
    except Exception as e:
        LOGGER.error(f"Get Document Type: {e}. Mostly File not found!")
        return is_video, is_audio, is_image
    if result[0] and result[2] == 0:
        fields = jsonloads(result[0]).get("streams")
        if fields is None:
            LOGGER.error(f"get_document_type: {result}")
            return is_video, is_audio, is_image
        for stream in fields:
            if stream.get("codec_type") == "video":
                if stream.get("codec_name", "").lower() not in (
                    "mjpeg",
                    "png",
                    "bmp",
                    "webp",
                ):
                    is_video = True
            elif stream.get("codec_type") == "audio":
                is_audio = True
    return is_video, is_audio, is_image


async def get_audio_thumb(audio_file):
    from helpers import cmd_exec

    des_dir = "Thumbnails"
    if not await aiopath.exists(des_dir):
        await mkdir(des_dir)
    des_dir = ospath.join(des_dir, f"{time()}.jpg")
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        audio_file,
        "-an",
        "-vcodec",
        "copy",
        des_dir,
    ]
    status = await create_subprocess_exec(*cmd, stderr=PIPE)
    if await status.wait() != 0 or not await aiopath.exists(des_dir):
        err = (await status.stderr.read()).decode().strip()
        LOGGER.error(
            f"Error while extracting thumbnail from audio. Name: {audio_file} stderr: {err}"
        )
        return None
    return des_dir


async def take_ss(video_file, duration=None, total=1):
    from helpers import sync_to_async

    des_dir = ospath.join("Thumbnails", f"{time()}")
    await makedirs(des_dir, exist_ok=True)
    if duration is None:
        duration = (await get_media_info(video_file))[0]
    if duration == 0:
        duration = 3
    duration = duration - (duration * 2 / 100)
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        "",
        "-i",
        video_file,
        "-vf",
        "thumbnail",
        "-frames:v",
        "1",
        des_dir,
    ]
    tasks = []
    for i in range(1, total + 1):
        cmd[5] = str((duration // total) * i)
        cmd[-1] = ospath.join(des_dir, f"{i}.jpg")
        tasks.append(create_subprocess_exec(*cmd, stderr=PIPE))
    status = await gather(*tasks)
    for task in status:
        await task.wait()
    if await aiopath.exists(ospath.join(des_dir, "1.jpg")):
        with Image.open(ospath.join(des_dir, "1.jpg")) as img:
            img.convert("RGB").save(ospath.join(des_dir, "1.jpg"), "JPEG")
        return ospath.join(des_dir, "1.jpg")
    return None


MAX_TG_CAPTION_LENGTH = 1024

DEFAULT_RICH_AUTO_CAPTION = (
    "<b>📂 𝐅ɪʟᴇ𝐍ᴀᴍᴇ :</b> <code>{filename}</code>\n"
    "<b>📦 𝐅ɪʟᴇ𝐒ɪᴢᴇ :</b> <code>{size}</code>\n"
    "<b>🎬 𝐐ᴜᴀʟɪᴛʏ :</b> <code>{quality}</code>\n"
    "<b>🎧 𝐀ᴜᴅɪᴏ :</b> <code>{audios}</code>\n"
    "<b>💬 𝐒ᴜʙᴛɪᴛʟᴇs :</b> <code>{subtitles}</code>\n"
    "<b>⏱ 𝐃ᴜʀᴀᴛɪᴏɴ :</b> <code>{duration}</code>"
)

_CAPTION_KEY_ALIASES = {
    "fn": "filename",
    "name": "filename",
    "file_name": "filename",
    "title": "filename",
    "sz": "size",
    "filesize": "size",
    "file_size": "size",
    "dur": "duration",
    "time": "duration",
    "length": "duration",
    "qual": "quality",
    "res": "quality",
    "resolution": "quality",
    "aud": "audios",
    "audio": "audios",
    "sub": "subtitles",
    "subs": "subtitles",
    "subtitle": "subtitles",
    "s": "season",
    "ep": "episode",
    "epi": "episode",
    "yr": "year",
    "ext": "formate",
    "format": "formate",
    "hash": "md5_hash",
    "md5": "md5_hash",
}


class SafeCaptionFormatDict(dict):
    def __missing__(self, key):
        k_low = str(key).lower().strip()
        if k_low in _CAPTION_KEY_ALIASES and _CAPTION_KEY_ALIASES[k_low] in self:
            return self[_CAPTION_KEY_ALIASES[k_low]]
        if k_low in self:
            return self[k_low]
        return "{" + str(key) + "}"


def safe_render_caption_template(template: str, cap_dict: dict) -> str:
    if not template:
        return ""
    safe_map = SafeCaptionFormatDict(cap_dict)

    def _repl(match):
        raw_key = match.group(1).strip()
        if not raw_key:
            return match.group(0)
        key_name = raw_key.split(":")[0].split("!")[0].strip()
        if key_name in safe_map:
            return str(safe_map[key_name])
        k_low = key_name.lower()
        if k_low in _CAPTION_KEY_ALIASES and _CAPTION_KEY_ALIASES[k_low] in safe_map:
            return str(safe_map[_CAPTION_KEY_ALIASES[k_low]])
        if k_low in safe_map:
            return str(safe_map[k_low])
        return match.group(0)

    return re_sub(r"\{([a-zA-Z0-9_]+(?:[:!][^{}]*)?)\}", _repl, template)


def truncate_tg_caption(caption: str, limit: int = MAX_TG_CAPTION_LENGTH) -> str:
    if not caption:
        return caption
    from helpers import visible_html_len, strip_html_custom_emojis

    if visible_html_len(caption) <= limit and len(caption) <= limit * 3:
        return caption

    stripped = strip_html_custom_emojis(caption)
    if len(stripped) <= limit:
        return stripped
    return stripped[: limit - 3] + "..."


def _clean_extracted_title(raw_title: str) -> str:
    if not raw_title:
        return "Video"
    t = raw_title
    t = re_sub(r"https?://\S+", "", t, flags=I)
    t = re_sub(r"@[A-Za-z0-9_]+", "", t)
    t = re_sub(r"\[[^\]]*\]|\([^\)]*\)", " ", t)
    t = re_sub(
        r"\b(2160p|1440p|1080p|720p|540p|480p|360p|240p|4k|2k|uhd|fhd|hd|"
        r"web-?dl|webrip|bluray|brrip|hdrip|dvdrip|camrip|hdtv|"
        r"x264|x265|h\.?264|h\.?265|hevc|avc|10bit|8bit|hdr|dv|"
        r"aac|ddp?5\.?1|ac3|eac3|atmos|flac|mp3|dual[\s._-]*audio|multi[\s._-]*audio|"
        r"esub|esubs|msubs|subs|hindi|english|tamil|telugu|malayalam|kannada|japanese|korean)\b.*",
        "",
        t,
        flags=I,
    )
    t = re_sub(r"[._\-]+", " ", t)
    t = re_sub(r"\s+", " ", t).strip()
    return t if len(t) >= 2 else raw_title.replace(".", " ").replace("_", " ").strip()


def apply_auto_rename(
    file_name: str,
    mode: str,
    template: str = "",
    season: str = "",
    episode: str = "",
    quality: str = "",
    year: str = "",
    ext: str = "",
    part: str = "",
) -> str:
    if not mode:
        return file_name

    part_suffix = ""
    base_with_ext = file_name
    if m_part := re_search(r"(\.part\d+\..+|\.0*\d+)$", file_name, flags=I):
        part_suffix = m_part.group(1)
        if not part:
            m_num = re_search(r"\d+", part_suffix)
            part = m_num.group(0) if m_num else ""
        if m_part.group(1).lower().startswith(".part"):
            sub_ext = "." + part_suffix.rsplit(".", 1)[-1]
            base_with_ext = (
                file_name[: -len(part_suffix)] + sub_ext
            )
            part_suffix = part_suffix[: -(len(sub_ext))]
        else:
            base_with_ext = file_name[: -len(part_suffix)]

    raw_base, real_ext = ospath.splitext(base_with_ext)
    if not real_ext and ext:
        real_ext = f".{ext.lstrip('.')}"

    m_se = re_search(
        r"(?:S(\d{1,3})[\s._-]*E(\d{1,4})|Season[\s._-]*(\d{1,3})[\s._-]*Episode[\s._-]*(\d{1,4})|\b(\d{1,2})x(\d{1,3})\b)",
        raw_base,
        flags=I,
    )
    if m_se:
        s_val = m_se.group(1) or m_se.group(3) or m_se.group(5)
        e_val = m_se.group(2) or m_se.group(4) or m_se.group(6)
        if s_val and not season:
            season = f"{int(s_val):02d}"
        if e_val and not episode:
            episode = f"{int(e_val):02d}"
        title_part = raw_base[: m_se.start()]
    else:
        m_ep = re_search(r"\b(?:E|EP|Episode)[\s._-]*(\d{1,4})\b", raw_base, flags=I)
        if m_ep and not episode:
            episode = f"{int(m_ep.group(1)):02d}"
            title_part = raw_base[: m_ep.start()]
        else:
            title_part = raw_base

    if not quality:
        m_q = re_search(
            r"\b(2160p|1440p|1080p|720p|540p|480p|360p|240p|4K|2K)\b",
            raw_base,
            flags=I,
        )
        if m_q:
            quality = m_q.group(1)

    if not year:
        m_yr = re_search(r"\b(19\d{2}|20\d{2})\b", raw_base)
        if m_yr:
            year = m_yr.group(1)

    clean_title = _clean_extracted_title(title_part) or _clean_extracted_title(raw_base)

    audio_tag = ""
    if re_search(r"dual[\s._-]*audio", raw_base, flags=I):
        audio_tag = "Dual Audio"
    elif re_search(r"multi[\s._-]*audio", raw_base, flags=I):
        audio_tag = "Multi Audio"
    else:
        langs_found = []
        for lang_w in ("Hindi", "English", "Tamil", "Telugu", "Malayalam", "Japanese", "Korean"):
            if re_search(rf"\b{lang_w}\b", raw_base, flags=I):
                langs_found.append(lang_w)
        if langs_found:
            audio_tag = " + ".join(langs_found[:2])

    if mode == "custom" and template:
        tokens = {
            "title": clean_title,
            "name": clean_title,
            "season": f"S{season}" if season and not str(season).upper().startswith("S") else (season or ""),
            "s": season or "",
            "episode": f"E{episode}" if episode and not str(episode).upper().startswith("E") else (episode or ""),
            "ep": episode or "",
            "e": episode or "",
            "quality": quality or "",
            "q": quality or "",
            "audio": audio_tag,
            "year": year or "",
            "part": f"Part-{part}" if part else "",
            "ext": real_ext.lstrip("."),
        }
        rendered = safe_render_caption_template(template, tokens)
        rendered = re_sub(r"\[\s*\]|\(\s*\)", "", rendered)
        rendered = re_sub(r"\s*-\s*-\s*", " - ", rendered)
        rendered = re_sub(r"\s+", " ", rendered).strip(" -._")
        if rendered:
            if not rendered.lower().endswith(real_ext.lower()):
                rendered = f"{rendered}{part_suffix}{real_ext}"
            else:
                r_base, r_ext = ospath.splitext(rendered)
                rendered = f"{r_base}{part_suffix}{r_ext}"
            return rendered

    parts_out = [clean_title]
    if year and year not in clean_title:
        parts_out.append(f"({year})")
    if season and episode:
        s_num = f"{int(season):02d}" if str(season).isdigit() else season
        e_num = f"{int(episode):02d}" if str(episode).isdigit() else episode
        parts_out.append(f"S{s_num}E{e_num}")
    elif episode:
        e_num = f"{int(episode):02d}" if str(episode).isdigit() else episode
        parts_out.append(f"E{e_num}")
    elif season:
        s_num = f"{int(season):02d}" if str(season).isdigit() else season
        parts_out.append(f"S{s_num}")

    if quality:
        parts_out.append(f"[{quality}]")
    if audio_tag:
        parts_out.append(f"[{audio_tag}]")

    new_base = " ".join(p for p in parts_out if p).strip()
    new_base = re_sub(r'[\\/*?:"<>|]', "", new_base)
    if not new_base:
        return file_name
    return f"{new_base}{part_suffix}{real_ext}"


def decode_url_filename(name: str) -> str:
    if not name or not isinstance(name, str):
        return name or ""
    from urllib.parse import unquote
    from html import unescape as html_unescape

    cleaned = re_sub(r"^(?:UTF-8|utf-8)''", "", name.strip())
    for _ in range(3):
        unq = unquote(cleaned)
        if unq == cleaned:
            break
        cleaned = unq
    cleaned = html_unescape(cleaned)
    # Replace stray % used as word separators (while keeping valid percentages like "100% ")
    cleaned = re_sub(r"(?<!\d)%+|%+(?=[A-Za-z])", " ", cleaned)
    cleaned = cleaned.replace("/", " ").replace("\\", " ").replace("\x00", "")
    cleaned = re_sub(r" {2,}", " ", cleaned).strip()
    return cleaned or name.strip()


async def format_filename(
    file_, user_id, dirpath=None, isMirror=False, return_display_name=False
):
    from helpers import (
        sync_to_async,
        cmd_exec,
        get_readable_file_size,
        get_readable_time,
    )
    from admin_vip import is_premium_user, is_owner_or_sudo

    user_dict = user_data.get(user_id, {})
    is_vip = is_owner_or_sudo(user_id) or is_premium_user(user_id)
    ftag = "m" if isMirror else "l"
    prefix = user_dict.get(f"{ftag}prefix", "")
    remname = user_dict.get(f"{ftag}remname", "")
    suffix = user_dict.get(f"{ftag}suffix", "")
    lcaption = user_dict.get("lcaption", "")
    auto_caption_on = bool(is_vip and user_dict.get("auto_caption", False))
    auto_rename_mode = user_dict.get("auto_rename", "") if is_vip else ""
    if auto_rename_mode is True:
        auto_rename_mode = "auto"
    auto_rename_fmt = user_dict.get("auto_rename_fmt", "") if is_vip else ""

    file_ = decode_url_filename(file_)
    prefile_ = file_
    file_ = re_sub(r"www\S+", "", file_).strip() or prefile_

    if remname:
        if not remname.startswith("|"):
            remname = f"|{remname}"
        remname = remname.replace(r"\s", " ")
        slit = remname.split("|")
        __newFileName = ospath.splitext(file_)[0]
        for rep in range(1, len(slit)):
            args = slit[rep].split(":")
            if len(args) == 3:
                __newFileName = re_sub(
                    args[0], args[1], __newFileName, int(args[2])
                )
            elif len(args) == 2:
                __newFileName = re_sub(args[0], args[1], __newFileName)
            elif len(args) == 1:
                __newFileName = re_sub(args[0], "", __newFileName)
        file_ = __newFileName + ospath.splitext(file_)[1]
        LOGGER.info(f"New Remname : {file_}")

    nfile_ = file_
    if prefix:
        nfile_ = prefix.replace(r"\s", " ") + file_
        prefix = re_sub(r"<.*?>", "", prefix).replace(r"\s", " ")
        if not file_.startswith(prefix):
            file_ = f"{prefix}{file_}"

    if suffix and not isMirror:
        suffix_clean = suffix.replace(r"\s", " ")
        nsuffix = re_sub(r"<.*?>", "", suffix_clean)
        pathSplit = ospath.splitext(file_)
        if len(pathSplit[1]) > 1:
            file_ = f"{pathSplit[0]}{nsuffix}{pathSplit[1]}"
            nfile_ = f"{ospath.splitext(nfile_)[0]}{suffix_clean}{pathSplit[1]}"
        else:
            file_ = f"{file_}{nsuffix}"
            nfile_ = f"{nfile_}{suffix_clean}"

    cap_font = config_dict.get("CAPTION_FONT", "code")
    cap_mono = (
        f"<{cap_font}>{nfile_}</{cap_font}>"
        if cap_font
        else nfile_
    )

    if auto_rename_mode and not prefix and not suffix and not remname:
        try:
            renamed = apply_auto_rename(
                file_,
                mode=str(auto_rename_mode),
                template=str(auto_rename_fmt or ""),
            )
            if renamed and renamed != file_:
                file_ = renamed
                nfile_ = renamed
                cap_mono = (
                    f"<{cap_font}>{nfile_}</{cap_font}>"
                    if cap_font
                    else nfile_
                )
                LOGGER.info(f"Smart Auto-Rename Applied: {prefile_} -> {file_}")
        except Exception as ar_err:
            LOGGER.warning(f"Auto-rename skipped due to error: {ar_err}")

    clean_display_name = re_sub(r"<.*?>", "", nfile_)

    use_rich_caption = bool((lcaption or auto_caption_on) and dirpath and not isMirror)
    if use_rich_caption:
        effective_caption_tpl = (
            lcaption if lcaption else DEFAULT_RICH_AUTO_CAPTION
        )

        def lowerVars(match):
            return f"{{{match.group(1).lower()}}}"

        effective_caption_tpl = (
            effective_caption_tpl.replace(r"\|", "%%")
            .replace(r"\{", "&%&")
            .replace(r"\}", "$%$")
            .replace(r"\s", " ")
        )
        slit = effective_caption_tpl.split("|")
        slit[0] = re_sub(r"\{([^}]+)\}", lowerVars, slit[0])
        up_path = ospath.join(dirpath, prefile_)
        dur, qual, lang, subs = 0, "", "", ""
        fsize_bytes = 0
        try:
            fsize_bytes = await aiopath.getsize(up_path)
        except Exception:
            fsize_bytes = 0
        is_video, is_audio, _ = await get_document_type(up_path)
        if is_video or is_audio:
            try:
                result = await cmd_exec(
                    [
                        "ffprobe",
                        "-hide_banner",
                        "-loglevel",
                        "error",
                        "-print_format",
                        "json",
                        "-show_format",
                        "-show_streams",
                        up_path,
                    ]
                )
                if result[0] and result[2] == 0:
                    ffresult = jsonloads(result[0])
                    fields = ffresult.get("format")
                    if fields:
                        dur = round(float(fields.get("duration", 0)))
                    streams = ffresult.get("streams", [])
                    if streams:
                        for stream in streams:
                            if stream.get("codec_type") == "video" and not qual:
                                h = int(stream.get("height") or 0)
                                w = int(stream.get("width") or 0)
                                if h and w:
                                    if h in (480, 540, 720, 1080, 1440, 2160):
                                        qual = f"{h}p"
                                    elif w >= 3800 or h >= 2000:
                                        qual = "2160p (4K)"
                                    elif w >= 2500 or h >= 1400:
                                        qual = "1440p (2K)"
                                    elif w >= 1900 or h >= 1000:
                                        qual = "1080p (FHD)"
                                    elif w >= 1200 or h >= 700:
                                        qual = "720p (HD)"
                                    elif w >= 800 or h >= 460:
                                        qual = "480p (SD)"
                                    elif h >= 340:
                                        qual = "360p"
                                    else:
                                        qual = f"{h}p"
                            elif stream.get("codec_type") == "audio":
                                l_code = stream.get("tags", {}).get("language", "")
                                try:
                                    l_name = (
                                        Language.get(l_code).display_name()
                                        if l_code and l_code.lower() != "und"
                                        else ""
                                    )
                                except Exception:
                                    l_name = l_code
                                if l_name and l_name not in lang:
                                    lang += f"{l_name}, "
                            elif stream.get("codec_type") == "subtitle":
                                s_code = stream.get("tags", {}).get("language", "")
                                try:
                                    s_name = (
                                        Language.get(s_code).display_name()
                                        if s_code and s_code.lower() != "und"
                                        else ""
                                    )
                                except Exception:
                                    s_name = s_code
                                if s_name and s_name not in subs:
                                    subs += f"{s_name}, "
            except Exception as probe_err:
                LOGGER.warning(f"Caption ffprobe warning: {probe_err}")

        lang = lang[:-2] if lang else "Unknown"
        subs = subs[:-2] if subs else "None"
        qual = qual or "Original"

        if match := re_findall(
            r"S(\d+)(?:E|EP)(\d+)|S(\d+)\s*(?:E|EP|-)\s*(\d+)",
            prefile_,
            re_I := I,
        ):
            match = match[0]
            season = match[0] or match[2]
            episode = match[1] or match[3]
        else:
            season = (
                match[0]
                if (match := re_findall(r"(?:S|Season)\s*(\d+)", prefile_, I))
                else ""
            )
            episode = (
                match[0]
                if (
                    match := re_findall(
                        r"(?:E|EP|Episode)\s*(\d+)", prefile_, I
                    )
                )
                else ""
            )
        year = (
            match[-1]
            if (match := re_findall(r"\b(19\d{2}|20\d{2})\b", prefile_))
            else ""
        )

        need_md5 = "{md5_hash}" in slit[0] or "{md5}" in slit[0] or "{hash}" in slit[0]

        def _get_md5(file_path):
            md5_hash = md5()
            with open(file_path, "rb") as f:
                for byte_block in iter(lambda: f.read(65536), b""):
                    md5_hash.update(byte_block)
            return md5_hash.hexdigest()

        md5_val = (await sync_to_async(_get_md5, up_path)) if need_md5 else ""
        file_ext = ospath.splitext(nfile_)[-1].lstrip(".") or "bin"
        cap_dict = {
            "filename": nfile_,
            "size": get_readable_file_size(fsize_bytes),
            "duration": get_readable_time(dur, True) if dur else "N/A",
            "quality": qual,
            "audios": lang,
            "subtitles": subs,
            "md5_hash": md5_val,
            "season": f"{int(season):02d}" if str(season).isdigit() else (season or "N/A"),
            "episode": f"{int(episode):02d}" if str(episode).isdigit() else (episode or "N/A"),
            "year": year or "N/A",
            "formate": file_ext,
            "id": str(int(time()))[-4:],
            "time": strftime("%I:%M:%S %p"),
            "date": strftime("%d/%b/%Y"),
        }

        if not lcaption and auto_caption_on and not (is_video or is_audio):
            cap_mono = (
                f"<b>📂 𝐅ɪʟᴇ𝐍ᴀᴍᴇ :</b> <code>{escape(nfile_)}</code>\n"
                f"<b>📦 𝐅ɪʟᴇ𝐒ɪᴢᴇ :</b> <code>{cap_dict['size']}</code>\n"
                f"<b>📄 𝐅ᴏʀᴍᴀᴛ :</b> <code>{escape(file_ext.upper())}</code>"
            )
        else:
            cap_mono = safe_render_caption_template(slit[0], cap_dict)

        if len(slit) > 1:
            for rep in range(1, len(slit)):
                args = slit[rep].split(":")
                if len(args) == 3:
                    cap_mono = cap_mono.replace(args[0], args[1], int(args[2]))
                elif len(args) == 2:
                    cap_mono = cap_mono.replace(args[0], args[1])
                elif len(args) == 1:
                    cap_mono = cap_mono.replace(args[0], "")
        cap_mono = (
            cap_mono.replace("%%", "|").replace("&%&", "{").replace("$%$", "}")
        )
        cap_mono = truncate_tg_caption(cap_mono)
    if return_display_name:
        return file_, cap_mono, clean_display_name
    return file_, cap_mono


# ============================================================================
# 4. ILLEGAL & 18+ CONTENT GUARD (ANTI-BAN SHIELD)
# ============================================================================

_CRITICAL_PATTERNS = [
    (
        re_compile(
            r"\b("
            r"csam|child[\s._-]*p[o0]rn|child[\s._-]*s[e3]x|child[\s._-]*abuse|"
            r"cp[\s._-]*(?:vid|video|leak|mega|pack|link|collection|folder|group|channel|porn)|"
            r"p[e3]d[o0](?:phile|philia|bear|vid|leak)?|"
            r"l[o0]li(?:con|ta[\s._-]*sex)?|sh[o0]ta(?:con)?|"
            r"pthc|kiddy[\s._-]*p[o0]rn|kiddie[\s._-]*p[o0]rn|"
            r"underage[\s._-]*(?:sex|porn|nude|naked|xxx|leak|girl|boy)|"
            r"minor[\s._-]*(?:sex|porn|nude|naked|xxx|leak|abuse)|"
            r"preteen[\s._-]*(?:sex|porn|nude|xxx|model)|"
            r"jailbait|12yo|13yo|14yo|15yo|16yo|17yo|"
            r"schoolgirl[\s._-]*(?:rape|mms[\s._-]*leak|nude[\s._-]*leak)"
            r")\b",
            I,
        ),
        "Child Sexual Abuse Material (CSAM / Minor Exploitation) — Strictly Prohibited",
    ),
    (
        re_compile(
            r"\b("
            r"rape[\s._-]*(?:video|vid|porn|sex|mms|clip|gang|real|forced|victim|leak|tape|scene)|"
            r"gang[\s._-]*rape|forced[\s._-]*(?:sex|rape|incest)|"
            r"non[\s._-]*consensual[\s._-]*(?:sex|porn|nude)|"
            r"revenge[\s._-]*p[o0]rn|hidden[\s._-]*cam[\s._-]*(?:rape|toilet|bathroom)|"
            r"blackmail[\s._-]*(?:sex|porn|mms|nude)|"
            r"snuff[\s._-]*(?:film|video|gore)|bestiality|zoophilia|necrophilia"
            r")\b",
            I,
        ),
        "Non-Consensual Sexual Violence / Rape / Extreme Illegal Content — Strictly Prohibited",
    ),
    (
        re_compile(
            r"\b("
            r"xxx[\s._-]*(?:video|porn|hd|full|clip|mms|movie|sex)|"
            r"xvideos|xnxx|pornhub|xhamster|redtube|youporn|spankbang|brazzers|naughtyamerica|onlyfans[\s._-]*(?:leak|nude|porn|sex|mega)|"
            r"blowjob|handjob|cumshot|creampie|gangbang|anal[\s._-]*sex|hardcore[\s._-]*porn|incest[\s._-]*(?:porn|sex|taboo)|"
            r"desi[\s._-]*(?:mms[\s._-]*sex|leaked[\s._-]*nude|bhabhi[\s._-]*sex|porn[\s._-]*video)|"
            r"nude[\s._-]*(?:mms[\s._-]*leak|sex[\s._-]*tape|onlyfans[\s._-]*leak)|"
            r"18\+[\s._-]*(?:adult[\s._-]*porn|sex[\s._-]*video|xxx|nude[\s._-]*leak)|"
            r"jav[\s._-]*(?:uncensored|porn|xxx)|hentai[\s._-]*(?:uncensored|rape|loli)"
            r")\b",
            I,
        ),
        "18+ Adult / Pornographic Content (Telegram ToS & Bot Ban Risk) — Blocked",
    ),
]


def is_prohibited_text(text: str) -> tuple[bool, str]:
    if not text:
        return False, ""

    cleaned = str(text)
    for pattern, reason in _CRITICAL_PATTERNS:
        match = pattern.search(cleaned)
        if match:
            matched_word = match.group(0)
            return True, f"{reason} [Matched: '{matched_word}']"

    custom_kw = config_dict.get("BANNED_KEYWORDS", "")
    if custom_kw:
        for kw in str(custom_kw).split(","):
            kw = kw.strip()
            if len(kw) >= 3 and re_compile(rf"\b{re_escape(kw)}\b", I).search(cleaned):
                return True, f"Blocked Keyword ('{kw}')"

    return False, ""


async def scan_downloaded_path(path: str, source_url: str = "", extra_text: str = "") -> tuple[bool, str]:
    if not config_dict.get("BLOCK_ILLEGAL_CONTENT", True):
        return False, ""

    combined_meta = f"{source_url} {extra_text} {ospath.basename(str(path))}"
    banned, reason = is_prohibited_text(combined_meta)
    if banned:
        return True, reason

    if not path or not await aiopath.exists(path):
        return False, ""

    if await aiopath.isfile(path):
        fname = ospath.basename(path)
        banned, reason = is_prohibited_text(fname)
        if banned:
            return True, f"{reason} in file '{fname}'"
        return False, ""

    for root, dirs, files in walk(path):
        for d in dirs:
            banned, reason = is_prohibited_text(d)
            if banned:
                return True, f"{reason} in folder '{d}'"
        for f in files:
            banned, reason = is_prohibited_text(f)
            if banned:
                return True, f"{reason} in file '{f}'"

    return False, ""
