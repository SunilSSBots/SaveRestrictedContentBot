#!/usr/bin/env python3
# Join Our Telegram Channel :- @SSBotsUpdates
# Subscribe YouTube Channel For More Bots Updates :- SunilWebTricks
# Ask Doubt Contact Me On telegram @Sunil_Sharma_2_0_Bot

from aiofiles import open as aiopen
from aiofiles.os import path as aiopath, makedirs
from dotenv import dotenv_values
from motor.motor_asyncio import AsyncIOMotorClient
from pymongo.errors import PyMongoError

from config import (
    DATABASE_URL,
    user_data,
    LOGGER,
    bot_id,
    config_dict,
)


class DbManger:
    _shared_conn = None
    _shared_db = None

    def __init__(self):
        self.__err = False
        self.__db = None
        self.__conn = None
        self.__connect()

    def __connect(self):
        if not DATABASE_URL:
            self.__err = True
            return
        try:
            if DbManger._shared_conn is None or DbManger._shared_db is None:
                DbManger._shared_conn = AsyncIOMotorClient(DATABASE_URL)
                DbManger._shared_db = DbManger._shared_conn.saverestrict
            self.__conn = DbManger._shared_conn
            self.__db = DbManger._shared_db
        except PyMongoError as e:
            LOGGER.error(f"Error in DB connection: {e}")
            self.__err = True

    async def db_load(self):
        if self.__err:
            return
        await self.__db.settings.config.replace_one(
            {"_id": bot_id}, dict(config_dict), upsert=True
        )
        if await self.__db.users[bot_id].find_one():
            rows = self.__db.users[bot_id].find({})
            async for row in rows:
                uid = row["_id"]
                del row["_id"]
                thumb_path = f"Thumbnails/{uid}.jpg"
                token_pickle_path = f"tokens/{uid}.pickle"
                if row.get("thumb"):
                    if not await aiopath.exists("Thumbnails"):
                        await makedirs("Thumbnails")
                    async with aiopen(thumb_path, "wb+") as f:
                        await f.write(row["thumb"])
                    row["thumb"] = thumb_path
                if row.get("TOKEN_PICKLE"):
                    if not await aiopath.exists("tokens"):
                        await makedirs("tokens")
                    async with aiopen(token_pickle_path, "wb+") as f:
                        await f.write(row["TOKEN_PICKLE"])
                    row["TOKEN_PICKLE"] = token_pickle_path
                existing = user_data.get(uid, {})
                for env_flag in ("is_sudo", "is_auth", "is_blacklist"):
                    if existing.get(env_flag) and not row.get(env_flag):
                        row[env_flag] = True
                if existing.get("topic_ids"):
                    merged_topics = list(
                        dict.fromkeys(
                            list(row.get("topic_ids", [])) + list(existing["topic_ids"])
                        )
                    )
                    row["topic_ids"] = merged_topics
                user_data[uid] = row
            LOGGER.info(f"Database Users Sync        : {len(user_data)} Users Loaded ✅")

    async def update_deploy_config(self):
        if self.__err:
            return
        current_config = dict(dotenv_values("config.env"))
        await self.__db.settings.deployConfig.replace_one(
            {"_id": bot_id}, current_config, upsert=True
        )

    async def update_config(self, dict_):
        if self.__err:
            return
        await self.__db.settings.config.update_one(
            {"_id": bot_id}, {"$set": dict_}, upsert=True
        )

    async def update_private_file(self, path):
        if self.__err:
            return
        if await aiopath.exists(path):
            async with aiopen(path, "rb+") as pf:
                pf_bin = await pf.read()
        else:
            pf_bin = ""
        path = path.replace(".", "__")
        await self.__db.settings.files.update_one(
            {"_id": bot_id}, {"$set": {path: pf_bin}}, upsert=True
        )
        if path == "config__env":
            await self.update_deploy_config()

    async def update_user_data(self, user_id):
        if self.__err:
            return
        data = user_data.get(user_id, {}).copy()
        for key in ("thumb", "TOKEN_PICKLE", "token", "time"):
            data.pop(key, None)
        # Preserve binary thumb & TOKEN_PICKLE stored in MongoDB so replace_one never wipes them
        existing_bins = await self.__db.users[bot_id].find_one(
            {"_id": user_id}, {"thumb": 1, "TOKEN_PICKLE": 1}
        )
        if existing_bins:
            if existing_bins.get("thumb"):
                data["thumb"] = existing_bins["thumb"]
            if existing_bins.get("TOKEN_PICKLE"):
                data["TOKEN_PICKLE"] = existing_bins["TOKEN_PICKLE"]
        await self.__db.users[bot_id].replace_one({"_id": user_id}, data, upsert=True)

    async def update_user_doc(self, user_id, key, path=""):
        if self.__err:
            return
        if path and await aiopath.exists(path):
            async with aiopen(path, "rb+") as doc:
                doc_bin = await doc.read()
        else:
            doc_bin = ""
        await self.__db.users[bot_id].update_one(
            {"_id": user_id}, {"$set": {key: doc_bin}}, upsert=True
        )

    async def get_pm_uids(self):
        if self.__err:
            return []
        return [doc["_id"] async for doc in self.__db.pm_users[bot_id].find({})]

    async def update_pm_users(self, user_id):
        if self.__err:
            return False
        is_new = False
        if not bool(await self.__db.pm_users[bot_id].find_one({"_id": user_id})):
            await self.__db.pm_users[bot_id].insert_one({"_id": user_id})
            LOGGER.info(f"New PM User Added : {user_id}")
            is_new = True
        return is_new

    async def rm_pm_user(self, user_id):
        if self.__err:
            return
        await self.__db.pm_users[bot_id].delete_one({"_id": user_id})
