# app/db/task_repository.py
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

COLL = "tasks"

def _objid(x: str | ObjectId) -> ObjectId:
    return x if isinstance(x, ObjectId) else ObjectId(x)

def _as_public(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Mongo dökümanını API yanıtına çevirir."""
    return {
        "id": str(doc["_id"]),
        "owner_id": str(doc["owner_id"]),
        "project_id": str(doc["project_id"]),
        "title": doc["title"],
        "short_description": doc["short_description"],
        "long_description": doc.get("long_description"),
        "status": doc["status"],
        "due_date": doc.get("due_date"),
        "created_at": doc["created_at"],
    }

async def ensure_indexes(db: AsyncIOMotorDatabase) -> None:
    """init_db içinde bir kere çağrılmalı."""
    await db[COLL].create_index([("owner_id", 1)])
    await db[COLL].create_index([("project_id", 1)])
    await db[COLL].create_index([("owner_id", 1), ("project_id", 1)])

async def create_task(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    project_id: str,
    data: Dict[str, Any],
) -> str:
    doc = {
        "owner_id": _objid(owner_id),
        "project_id": _objid(project_id),
        "title": data["title"],
        "short_description": data["short_description"],
        "long_description": data.get("long_description"),
        "status": data.get("status", "todo"),
        "due_date": data.get("due_date"),
        "created_at": datetime.now(timezone.utc),
    }
    res = await db[COLL].insert_one(doc)
    return str(res.inserted_id)

async def list_tasks_for_project(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    project_id: str,
) -> List[Dict[str, Any]]:
    cursor = db[COLL].find(
        {"owner_id": _objid(owner_id), "project_id": _objid(project_id)}
    ).sort("created_at", -1)
    return [_as_public(d) async for d in cursor]

async def get_task(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    task_id: str,
) -> Optional[Dict[str, Any]]:
    doc = await db[COLL].find_one({"_id": _objid(task_id), "owner_id": _objid(owner_id)})
    return _as_public(doc) if doc else None

async def update_task(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    task_id: str,
    patch: Dict[str, Any],
) -> Optional[Dict[str, Any]]:
    patch2 = {k: v for k, v in patch.items() if v is not None}
    res = await db[COLL].find_one_and_update(
        {"_id": _objid(task_id), "owner_id": _objid(owner_id)},
        {"$set": patch2},
        return_document=True,
    )
    return _as_public(res) if res else None

async def delete_task(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    task_id: str,
) -> bool:
    res = await db[COLL].delete_one({"_id": _objid(task_id), "owner_id": _objid(owner_id)})
    return res.deleted_count == 1

async def list_my_tasks_recent(
    db: AsyncIOMotorDatabase,
    owner_id: str,
    days: int = 7,
) -> List[Dict[str, Any]]:
    since = datetime.now(timezone.utc) - timedelta(days=days)
    cursor = db[COLL].find(
        {"owner_id": _objid(owner_id), "created_at": {"$gte": since}}
    ).sort("created_at", -1)
    return [_as_public(d) async for d in cursor]
