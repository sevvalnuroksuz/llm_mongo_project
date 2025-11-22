from __future__ import annotations
import ast
import json
from datetime import datetime, timezone
from typing import Any, Dict, List

from bson import ObjectId
from fastapi import APIRouter, Depends, HTTPException, Query
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel

from app.core.database import get_db
from app.core.security import get_current_user
from app.db.task_repository import list_my_tasks_recent, get_task, update_task
from app.services.llm_service import LLMError, LLMService

router = APIRouter(tags=["AI"])


class ImproveTaskRequest(BaseModel):
    apply_changes: bool = False


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _format_due_date(value: Any) -> str:
    if not value:
        return "-"
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc).isoformat()
    return str(value)


def _build_summary_lines(tasks: List[Dict[str, Any]]) -> List[str]:
    lines: List[str] = []
    for task in tasks:
        lines.append(
            "- title: "
            f"{task.get('title')}, "
            f"short: {task.get('short_description','')}, "
            f"status: {task.get('status')}, "
            f"due: {_format_due_date(task.get('due_date'))}"
        )
    return lines


def _parse_plan_json(raw: str) -> Dict[str, Any]:
    trimmed = raw.strip()

    def _as_dict(content: Any) -> Dict[str, Any]:
        if isinstance(content, dict):
            return content
        raise HTTPException(status_code=502, detail="LLM plan response is not an object")

    try:
        return _as_dict(json.loads(trimmed))
    except json.JSONDecodeError:
        try:
            return _as_dict(ast.literal_eval(trimmed))
        except (ValueError, SyntaxError) as exc:
            raise HTTPException(status_code=502, detail="LLM returned malformed JSON for daily plan") from exc


@router.get(
    "/ai/summary/my-tasks",
    summary="AI: Görev Özeti",
    description="Son X gün içindeki görevleri LLM ile özetler. Türkçe madde madde özet ve çıkarımlar döner.",
)
async def ai_summary_my_tasks(
    days: int = Query(7, ge=1, le=30, description="Özetlenecek gün sayısı (1-30 arası)"),
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    user_id = user["id"]
    tasks = await list_my_tasks_recent(db, owner_id=user_id, days=days)

    if not tasks:
        return {
            "task_count": 0,
            "summary_text": "Son günlerde görev bulunamadı.",
            "generated_at": _iso(datetime.now(timezone.utc)),
        }

    lines = _build_summary_lines(tasks)
    prompt = (
        "Aşağıdaki görevleri Türkçe, madde madde özetle ve kısa çıkarımlar ekle:\n"
        + "\n".join(lines)
    )

    llm = LLMService()
    try:
        summary = await llm.generate(
            prompt,
            system_prompt="Kullanıcının görevlerini Türkçe, madde madde özetleyen bir asistansın.",
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    return {"task_count": len(tasks), "summary_text": summary, "generated_at": llm.now_iso()}


@router.post(
    "/ai/improve-task/{task_id}",
    summary="AI: Görev Açıklamasını İyileştir",
    description="Seçilen görevin açıklamasını LLM ile profesyonel, net ve anlaşılır hale getirir. Türkçe çıktı üretir.",
)
async def ai_improve_task(
    task_id: str,
    payload: ImproveTaskRequest,
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    user_id = user["id"]
    task = await get_task(db, user_id, task_id)
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")

    original = task.get("long_description") or task.get("short_description") or task.get("title", "")
    prompt = (
        "Şu açıklamayı proje yöneticisine uygun, profesyonel ve net biçimde Türkçe yeniden yaz:\n\n"
        + original
    )

    llm = LLMService()
    try:
        improved = await llm.generate(prompt, system_prompt="Kısa, profesyonel ve anlaşılır şekilde yaz.")
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if payload.apply_changes:
        await update_task(db, user_id, task_id, {"long_description": improved})

    return {"original": original, "improved": improved, "applied": payload.apply_changes}


@router.get(
    "/ai/daily-plan",
    summary="AI: Günlük Çalışma Planı",
    description="Bugün veya geçmiş due_date'e sahip görevler için 09:00-23:00 arası saatlik çalışma planı üretir.",
)
async def ai_daily_plan(
    db: AsyncIOMotorDatabase = Depends(get_db),
    user=Depends(get_current_user),
):
    user_id = user["id"]
    today = datetime.now(timezone.utc).date()
    end_of_day = datetime.combine(today, datetime.max.time(), tzinfo=timezone.utc)

    cursor = db["tasks"].find(
        {
            "owner_id": ObjectId(user_id),
            "due_date": {"$lte": end_of_day},
        }
    ).sort("due_date", 1)
    tasks = [{**task, "_id": str(task["_id"])} async for task in cursor]

    lines: List[str] = []
    for task in tasks:
        lines.append(
            f"- {task.get('title')} "
            f"(status: {task.get('status')}, short: {task.get('short_description','')}, due: {_format_due_date(task.get('due_date'))})"
        )

    prompt = (
        "Aşağıdaki görevler için 09:00–23:00 arası saat saat bir çalışma planı çıkar. "
        "Yanıtı JSON ver: {'time_blocks': [{'time': '09:00-10:00', 'task': '...'} , ...]}"
        "\nGörevler:\n"
        + ("\n".join(lines) if lines else "Görev yok.")
    )

    llm = LLMService()
    try:
        raw_plan = await llm.generate(
            prompt,
            system_prompt="Zaman bloklarıyla net ve uygulanabilir plan döndür.",
        )
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    plan = _parse_plan_json(raw_plan)
    time_blocks = plan.get("time_blocks")
    if not isinstance(time_blocks, list):
        raise HTTPException(status_code=502, detail="LLM plan must include a `time_blocks` list")

    return {
        "generated_at": llm.now_iso(),
        "task_count": len(tasks),
        "plan": plan,
        "llm_response": raw_plan,
    }
