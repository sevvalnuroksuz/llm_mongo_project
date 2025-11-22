# app/routes/project_routes.py
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status, Response
from motor.motor_asyncio import AsyncIOMotorDatabase

from app.core.database import get_db
from app.core.security import get_current_user  # JWT'den kullanıcıyı çözer
from app.models.project_models import ProjectCreate, ProjectUpdate, ProjectPublic
from app.db.project_repository import (
    create_project,
    list_projects,
    get_project,
    update_project,
    delete_project,
)

router = APIRouter(tags=["Projects"])
# Not: main.py içinde include_router(project_router, prefix="/projects") var.
# Bu dosyada path'ler "" ve "/{project_id}" olarak tanımlı.

def _safe_user_id(user: dict) -> str:
    """
    get_current_user genelde {"id": "...", "email": "..."} döner.
    Eski kod uyumluluğu için _id de kontrol ediliyor.
    """
    uid = user.get("id") or user.get("_id")
    if not uid:
        raise HTTPException(status_code=401, detail="Invalid user in context")
    return str(uid)

@router.post(
    "",
    summary="Proje Oluştur",
    description="Yeni bir proje oluşturur. Proje otomatik olarak mevcut kullanıcıya atanır.",
    response_model=ProjectPublic,
    status_code=status.HTTP_201_CREATED,
)
async def create_project_api(
    payload: ProjectCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Yeni proje oluşturur.
    
    - **name**: Proje adı (zorunlu)
    - **description**: Proje açıklaması (opsiyonel)
    
    Proje otomatik olarak giriş yapmış kullanıcıya atanır.
    """
    user_id = _safe_user_id(user)
    pid = await create_project(db, user_id=user_id, name=payload.name, description=payload.description)
    data = await get_project(db, user_id, pid)
    return data

@router.get(
    "",
    summary="Projeleri Listele",
    description="Mevcut kullanıcıya ait tüm projeleri listeler.",
    response_model=List[ProjectPublic],
)
async def list_projects_api(
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Kullanıcının tüm projelerini getirir.
    
    Sadece giriş yapmış kullanıcının projeleri döner.
    Projeler oluşturulma tarihine göre azalan sırada listelenir.
    """
    user_id = _safe_user_id(user)
    return await list_projects(db, user_id)

@router.get(
    "/{project_id}",
    summary="Proje Detayı",
    description="Belirtilen projenin detaylarını getirir. Sadece proje sahibi erişebilir.",
    response_model=ProjectPublic,
)
async def get_project_api(
    project_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Proje detaylarını getirir.
    
    - **project_id**: Proje ID'si (MongoDB ObjectId)
    
    Sadece projenin sahibi bu endpoint'e erişebilir.
    """
    user_id = _safe_user_id(user)
    data = await get_project(db, user_id, project_id)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return data

@router.patch(
    "/{project_id}",
    summary="Proje Güncelle (Kısmi)",
    description="Projenin belirtilen alanlarını günceller. Sadece gönderilen alanlar güncellenir.",
    response_model=ProjectPublic,
)
async def patch_project_api(
    project_id: str,
    payload: ProjectUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Projeyi kısmi olarak günceller.
    
    - **project_id**: Proje ID'si
    - **name**: Yeni proje adı (opsiyonel)
    - **description**: Yeni proje açıklaması (opsiyonel)
    
    Sadece gönderilen alanlar güncellenir.
    """
    user_id = _safe_user_id(user)
    data = await update_project(db, user_id, project_id, payload.dict(exclude_unset=True))
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return data

@router.put(
    "/{project_id}",
    summary="Proje Güncelle (Tam)",
    description="Projenin tüm alanlarını günceller. Gönderilmeyen alanlar varsayılan değerlere döner.",
    response_model=ProjectPublic,
)
async def put_project_api(
    project_id: str,
    payload: ProjectCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Projeyi tam olarak günceller.
    
    - **project_id**: Proje ID'si
    - **name**: Proje adı (zorunlu)
    - **description**: Proje açıklaması (opsiyonel)
    
    Tüm alanlar güncellenir.
    """
    user_id = _safe_user_id(user)
    data = await update_project(db, user_id, project_id, payload.dict())
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return data

@router.delete(
    "/{project_id}",
    summary="Proje Sil",
    description="Projeyi siler. Cascade delete ile projeye ait tüm task'ler de silinir.",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project_api(
    project_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user: dict = Depends(get_current_user),
):
    """
    Projeyi siler.
    
    - **project_id**: Proje ID'si
    
    Proje silindiğinde o projeye ait tüm task'ler otomatik olarak silinir (cascade delete).
    """
    user_id = _safe_user_id(user)
    ok = await delete_project(db, user_id, project_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Project not found")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
