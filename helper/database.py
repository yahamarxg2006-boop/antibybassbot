import motor.motor_asyncio
from pymongo import ReturnDocument

class MongoDB:
    _instances = {}

    def __new__(cls, uri: str, db_name: str):
        if (uri, db_name) not in cls._instances:
            instance = super().__new__(cls)
            instance.client = motor.motor_asyncio.AsyncIOMotorClient(uri)
            instance.db = instance.client[db_name]
            instance.user_data = instance.db["users"]
            instance.channel_data = instance.db["channels"]
            instance.verify_data = instance.db["verify_tokens"]
            cls._instances[(uri, db_name)] = instance
        return cls._instances[(uri, db_name)]
    
    async def set_channels(self, channels: list[int]):
        await self.user_data.update_one(
            {"_id": 1},
            {"$set": {"channels": channels}},
            upsert=True
        )
    
    async def get_channels(self) -> list[int]:
        data = await self.user_data.find_one({"_id": 1})
        return data.get("channels", []) if data else []
    
    async def add_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one(
            {"_id": channel_id},
            {"$addToSet": {"users": user_id}},  # avoids duplicates
            upsert=True
        )

    async def remove_channel_user(self, channel_id: int, user_id: int):
        await self.channel_data.update_one(
            {"_id": channel_id},
            {"$pull": {"users": user_id}}
        )

    async def get_channel_users(self, channel_id: int) -> list[int]:
        doc = await self.channel_data.find_one({"_id": channel_id})
        return doc.get("users", []) if doc else []
        
    async def is_user_in_channel(self, channel_id: int, user_id: int) -> bool:
        doc = await self.channel_data.find_one(
            {"_id": channel_id, "users": {"$in": [user_id]}},
            {"_id": 1}  # minimize fetched data
        )
        return doc is not None

    async def present_user(self, user_id: int) -> bool:
        found = await self.user_data.find_one({'_id': user_id})
        return bool(found)

    async def add_user(self, user_id: int, ban: bool = False):
        await self.user_data.insert_one({'_id': user_id, 'ban': ban})

    async def full_userbase(self) -> list[int]:
        user_docs = self.user_data.find()
        return [doc['_id'] async for doc in user_docs]

    async def del_user(self, user_id: int):
        await self.user_data.delete_one({'_id': user_id})

    async def ban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': True}})

    async def unban_user(self, user_id: int):
        await self.user_data.update_one({'_id': user_id}, {'$set': {'ban': False}})

    async def is_banned(self, user_id: int) -> bool:
        user = await self.user_data.find_one({'_id': user_id})
        return user.get('ban', False) if user else False

    # ---------- Verification / Anti-Bypass ----------

    async def create_verify_token(self, user_id: int, token: str, payload: str):
        """Store a one-time wrapper token mapping to the real file payload."""
        await self.verify_data.update_one(
            {"_id": token},
            {"$set": {
                "payload": payload,
                "used": False,
            }},
            upsert=True
        )

    async def claim_verify_token(self, token: str):
        """
        Atomically marks a wrapper token as used and returns the real file payload
        it points to, or None if the token doesn't exist or was already used
        (i.e. someone is trying to bypass / reuse a shortlink).
        """
        doc = await self.verify_data.find_one_and_update(
            {"_id": token, "used": False},
            {"$set": {"used": True}},
            return_document=ReturnDocument.AFTER
        )
        return doc.get("payload") if doc else None

    async def log_bypass_attempt(self, user_id: int) -> int:
        result = await self.user_data.find_one_and_update(
            {"_id": user_id},
            {"$inc": {"bypass_attempts": 1}},
            upsert=True,
            return_document=ReturnDocument.AFTER
        )
        return result.get("bypass_attempts", 1) if result else 1