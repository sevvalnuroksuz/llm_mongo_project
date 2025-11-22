from fastapi import APIRouter, Depends, HTTPException, status
from motor.motor_asyncio import AsyncIOMotorDatabase
from typing import Any
from app.models.user_models import UserCreate, UserLogin, UserPublic
from app.db.user_repository import create_user, verify_credentials
from app.core.security import create_access_token, get_current_user
from app.core.database import get_db

router = APIRouter(prefix="/auth", tags=["Auth"])

@router.post(
    "/register",
    summary="Kullanıcı Kaydı",
    description="Yeni kullanıcı kaydı oluşturur. Email benzersiz olmalıdır. Şifre hash'lenerek saklanır.",
    response_description="Oluşturulan kullanıcı bilgileri",
)
async def register(payload: UserCreate, db: AsyncIOMotorDatabase = Depends(get_db)) -> dict[str, Any]:
    """
    Yeni kullanıcı kaydı.
    
    - **email**: Kullanıcı email adresi (benzersiz, zorunlu)
    - **password**: Kullanıcı şifresi (hash'lenerek saklanır)
    - **full_name**: Kullanıcının tam adı
    """
    if await db["users"].find_one({"email": payload.email}):
        raise HTTPException(status_code=400, detail="Email already registered")
    user_id = await create_user(db, payload.email, payload.password, payload.full_name)
    return {"id": user_id, "email": payload.email, "full_name": payload.full_name}

@router.post(
    "/login",
    summary="Kullanıcı Girişi",
    description="Email ve şifre ile giriş yapar. Başarılı olursa JWT access token döner.",
    response_description="JWT access token",
)
async def login(payload: UserLogin, db: AsyncIOMotorDatabase = Depends(get_db)) -> dict[str, Any]:
    """
    Kullanıcı girişi ve JWT token üretimi.
    
    - **email**: Kayıtlı email adresi
    - **password**: Kullanıcı şifresi
    
    Başarılı girişte `access_token` döner. Bu token diğer endpoint'lerde 
    `Authorization: Bearer <token>` header'ı ile kullanılmalıdır.
    """
    user = await verify_credentials(db, payload.email, payload.password)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    token = create_access_token({"sub": str(user["_id"])})
    return {"access_token": token, "token_type": "bearer"}

@router.get(
    "/me",
    summary="Mevcut Kullanıcı Bilgileri",
    description="JWT token ile kimlik doğrulanmış kullanıcının bilgilerini döner.",
    response_model=UserPublic,
)
async def me(current_user: dict = Depends(get_current_user)) -> UserPublic:
    """
    Mevcut kullanıcı bilgilerini getirir.
    
    JWT token'dan kullanıcı bilgileri çözülür ve döndürülür.
    """
    return UserPublic(
        id=current_user["id"],
        email=current_user["email"],
        full_name=current_user.get("full_name", ""),
        created_at=current_user.get("created_at", "")
    )
