# app/routes/task_routes.py
from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import List
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.task_models import TaskCreate, TaskUpdate, TaskPublic
from app.db.task_repository import (
    create_task, list_tasks_for_project, get_task,
    update_task, delete_task
)

router = APIRouter(tags=["Tasks"])
# NOT: main.py içinde bu router'ı prefix vermeden include ediyoruz.
# Bu dosyada yollar tam path ile tanımlı.

@router.post(
    "/projects/{project_id}/tasks",
    summary="Task Oluştur",
    description="Belirtilen projeye yeni bir görev (task) ekler.",
    response_model=TaskPublic,
)
async def create_task_api(
    project_id: str,
    payload: TaskCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Yeni görev oluşturur.
    
    - **project_id**: Proje ID'si
    - **title**: Görev başlığı (zorunlu, 1-200 karakter)
    - **short_description**: Kısa açıklama (zorunlu, 1-500 karakter)
    - **long_description**: Detaylı açıklama (opsiyonel)
    - **status**: Görev durumu (todo, in_progress, done) - varsayılan: todo
    - **due_date**: Son tarih (opsiyonel)
    """
    user_id = user["id"]  # get_current_user -> {"id": "...", ...}
    task_id = await create_task(db, user_id, project_id, payload.dict())
    data = await get_task(db, user_id, task_id)
    return data

@router.get(
    "/projects/{project_id}/tasks",
    summary="Projeye Ait Task'leri Listele",
    description="Belirtilen projeye ait tüm görevleri listeler.",
    response_model=List[TaskPublic],
)
async def list_tasks_api(
    project_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Projeye ait görevleri getirir.
    
    - **project_id**: Proje ID'si
    
    Sadece kullanıcının sahip olduğu projeye ait görevler döner.
    Görevler oluşturulma tarihine göre azalan sırada listelenir.
    """
    user_id = user["id"]
    return await list_tasks_for_project(db, user_id, project_id)

@router.get(
    "/tasks/{task_id}",
    summary="Task Detayı",
    description="Belirtilen görevin detaylarını getirir. Sadece görev sahibi erişebilir.",
    response_model=TaskPublic,
)
async def get_task_api(
    task_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Görev detaylarını getirir.
    
    - **task_id**: Görev ID'si (MongoDB ObjectId)
    
    Sadece görevin sahibi bu endpoint'e erişebilir.
    """
    user_id = user["id"]
    data = await get_task(db, user_id, task_id)
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return data

@router.patch(
    "/tasks/{task_id}",
    summary="Task Güncelle (Kısmi)",
    description="Görevin belirtilen alanlarını günceller. Sadece gönderilen alanlar güncellenir.",
    response_model=TaskPublic,
)
async def patch_task_api(
    task_id: str,
    payload: TaskUpdate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Görevi kısmi olarak günceller.
    
    - **task_id**: Görev ID'si
    - **title**: Yeni başlık (opsiyonel)
    - **short_description**: Yeni kısa açıklama (opsiyonel)
    - **long_description**: Yeni detaylı açıklama (opsiyonel)
    - **status**: Yeni durum (opsiyonel)
    - **due_date**: Yeni son tarih (opsiyonel)
    
    Sadece gönderilen alanlar güncellenir.
    """
    user_id = user["id"]
    data = await update_task(db, user_id, task_id, payload.dict(exclude_unset=True))
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return data

@router.put(
    "/tasks/{task_id}",
    summary="Task Güncelle (Tam)",
    description="Görevin tüm alanlarını günceller. Gönderilmeyen alanlar varsayılan değerlere döner.",
    response_model=TaskPublic,
)
async def put_task_api(
    task_id: str,
    payload: TaskCreate,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Görevi tam olarak günceller.
    
    - **task_id**: Görev ID'si
    - **title**: Görev başlığı (zorunlu)
    - **short_description**: Kısa açıklama (zorunlu)
    - **long_description**: Detaylı açıklama (opsiyonel)
    - **status**: Görev durumu (opsiyonel)
    - **due_date**: Son tarih (opsiyonel)
    
    Tüm alanlar güncellenir.
    """
    user_id = user["id"]
    data = await update_task(db, user_id, task_id, payload.dict())
    if not data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
    return data

@router.delete(
    "/tasks/{task_id}",
    summary="Task Sil",
    description="Belirtilen görevi siler.",
    status_code=204,
)
async def delete_task_api(
    task_id: str,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    """
    Görevi siler.
    
    - **task_id**: Görev ID'si
    
    Sadece görevin sahibi bu işlemi yapabilir.
    """
    user_id = user["id"]
    ok = await delete_task(db, user_id, task_id)
    if not ok:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Task not found")
