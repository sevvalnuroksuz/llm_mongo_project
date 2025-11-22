# app/db/project_repository.py
from datetime import datetime
from typing import Dict, Any, List, Optional
from motor.motor_asyncio import AsyncIOMotorDatabase
from bson import ObjectId

COLL = "projects"

def _to_public(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": str(doc["_id"]),
        "name": doc["name"],
        "description": doc.get("description", ""),
        "owner_id": str(doc["owner_id"]),
        "created_at": doc["created_at"],
    }

async def create_project(db: AsyncIOMotorDatabase, user_id: str, name: str, description: Optional[str]) -> str:
    res = await db[COLL].insert_one({
        "owner_id": ObjectId(user_id),         # <= ObjectId olarak kaydediyoruz
        "name": name,
        "description": description or "",
        "created_at": datetime.utcnow(),
    })
    return str(res.inserted_id)

async def list_projects(db: AsyncIOMotorDatabase, user_id: str) -> List[Dict[str, Any]]:
    cursor = db[COLL].find({"owner_id": ObjectId(user_id)}).sort("created_at", -1)
    return [_to_public(d) async for d in cursor]

async def get_project(db: AsyncIOMotorDatabase, user_id: str, project_id: str) -> Optional[Dict[str, Any]]:
    doc = await db[COLL].find_one({
        "_id": ObjectId(project_id),
        "owner_id": ObjectId(user_id)
    })
    return _to_public(doc) if doc else None

async def update_project(db: AsyncIOMotorDatabase, user_id: str, project_id: str, updates: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    clean = {k: v for k, v in updates.items() if v is not None}
    if not clean:
        return await get_project(db, user_id, project_id)
    doc = await db[COLL].find_one_and_update(
        {"_id": ObjectId(project_id), "owner_id": ObjectId(user_id)},
        {"$set": clean},
        return_document=True,
    )
    return _to_public(doc) if doc else None

async def delete_project(db: AsyncIOMotorDatabase, user_id: str, project_id: str) -> bool:
    """
    Projeyi siler ve cascade delete olarak o projeye ait tüm task'leri de siler.
    """
    project_oid = ObjectId(project_id)
    owner_oid = ObjectId(user_id)
    
    # Önce projenin var olduğunu ve sahibinin doğru olduğunu kontrol et
    project = await db[COLL].find_one({"_id": project_oid, "owner_id": owner_oid})
    if not project:
        return False
    
    # Cascade delete: Projeye ait tüm task'leri sil
    tasks_deleted = await db["tasks"].delete_many({
        "project_id": project_oid,
        "owner_id": owner_oid
    })
    
    # Projeyi sil
    res = await db[COLL].delete_one({"_id": project_oid, "owner_id": owner_oid})
    return res.deleted_count == 1
