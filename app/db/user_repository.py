from typing import Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId
from datetime import datetime, timezone
from app.core.security import get_password_hash, verify_password

COLL = "users"

async def get_user_by_email(db: AsyncIOMotorDatabase, email: str) -> Optional[dict]:
    return await db[COLL].find_one({"email": email})

async def get_user_by_id(db: AsyncIOMotorDatabase, user_id: str) -> Optional[dict]:
    try:
        oid = ObjectId(user_id)
    except Exception:
        return None
    return await db[COLL].find_one({"_id": oid})

async def create_user(db: AsyncIOMotorDatabase, email: str, password: str, full_name: str) -> str:
    doc = {
        "email": email,
        "password_hash": get_password_hash(password),
        "full_name": full_name,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    res = await db[COLL].insert_one(doc)
    return str(res.inserted_id)

async def verify_credentials(db: AsyncIOMotorDatabase, email: str, password: str) -> Optional[dict]:
    u = await get_user_by_email(db, email)
    if not u or not verify_password(password, u.get("password_hash", "")):
        return None
    return u
