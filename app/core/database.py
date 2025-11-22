# app/core/database.py
from typing import AsyncGenerator, Optional
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from .config import MONGO_URI, MONGO_DB_NAME

_client: Optional[AsyncIOMotorClient] = None
_db: Optional[AsyncIOMotorDatabase] = None


async def _ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """Uygulama ilk ayağa kalkarken gerekli indexleri kurar."""
    # users.email -> unique
    await db["users"].create_index("email", unique=True)
    # projects.owner_id
    await db["projects"].create_index("owner_id")
    # tasks.owner_id + tasks.project_id (bileşik index)
    await db["tasks"].create_index([("owner_id", 1), ("project_id", 1)])


async def init_db() -> None:
    """Global Mongo client & db oluştur, bağlantıyı doğrula, indexleri kur."""
    global _client, _db

    if _client is not None and _db is not None:
        return  # zaten hazır

    # Biraz daha sağlam client oluşturma (timeout ekliyoruz)
    _client = AsyncIOMotorClient(
        MONGO_URI,
        serverSelectionTimeoutMS=5000,  # 5 sn içinde bağlanamazsa hata ver
    )
    _db = _client[MONGO_DB_NAME]

    # Bağlantı sağ mı diye ping at
    await _client.admin.command("ping")

    # Gerekli indexler
    try:
        await _ensure_indexes(_db)
    except Exception as e:
        # Index kurulumu başarısız olsa bile servis çalışmaya devam etsin;
        # loglayıp devam ediyoruz.
        print("[db] index create failed:", repr(e))


async def close_db() -> None:
    """Uygulama kapanırken bağlantıyı kapat."""
    global _client, _db
    if _client:
        _client.close()
    _client = None
    _db = None


def get_db_sync() -> AsyncIOMotorDatabase:
    """Sync dependency (async generator içinde kullanılacak)."""
    if _db is None:
        raise RuntimeError("Mongo client not initialized. Did you call init_db() at startup?")
    return _db


async def get_db() -> AsyncGenerator[AsyncIOMotorDatabase, None]:
    """FastAPI dependency."""
    yield get_db_sync()
