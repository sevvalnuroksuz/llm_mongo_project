# app/models/task_models.py
from enum import Enum
from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field

class TaskStatus(str, Enum):
    todo = "todo"
    in_progress = "in_progress"
    done = "done"

# İstek: yeni kayıt
class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    short_description: str = Field(..., min_length=1, max_length=500)
    long_description: Optional[str] = None
    status: TaskStatus = TaskStatus.todo
    due_date: Optional[datetime] = None

# İstek: güncelleme (kısmi)
class TaskUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200)
    short_description: Optional[str] = Field(None, min_length=1, max_length=500)
    long_description: Optional[str] = None
    status: Optional[TaskStatus] = None
    due_date: Optional[datetime] = None

# Yanıt modeli
class TaskPublic(BaseModel):
    id: str
    owner_id: str
    project_id: str
    title: str
    short_description: str
    long_description: Optional[str] = None
    status: TaskStatus
    due_date: Optional[datetime] = None
    created_at: datetime
