import logging
from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from datetime import datetime, timezone
from motor.motor_asyncio import AsyncIOMotorDatabase
from jose import JWTError
from bson.errors import InvalidId
from app.core.database import init_db, close_db, get_db
from app.core.config import DEBUG
from app.routes.auth_routes import router as auth_router
from app.routes.project_routes import router as project_router
from app.routes.task_routes import router as task_router
from app.routes.ai_routes import router as ai_router
from app.services.llm_service import LLMError
from app.core.rate_limit import rate_limit_middleware

# Logging yapılandırması
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="AI Task & Note Manager",
    version="0.2.0",
    description="""
    AI Destekli Görev & Not Yönetim Sistemi Backend API
    
    Bu API aşağıdaki özellikleri sunar:
    
    * **Auth**: Kullanıcı kayıt, giriş ve kimlik doğrulama (JWT)
    * **Projects**: Proje CRUD işlemleri
    * **Tasks**: Görev CRUD işlemleri
    * **AI**: LLM entegrasyonlu görev özeti, iyileştirme ve günlük plan
    
    Tüm endpoint'ler (health hariç) JWT token gerektirir.
    Rate limiting: 100 istek/dakika per IP (health endpoint muaf).
    """,
    contact={
        "name": "API Support",
    },
)

# Rate limiting middleware'i ekle (logging middleware'den önce olmalı)
app.middleware("http")(rate_limit_middleware)

# ==================== Exception Handlers ====================

@app.exception_handler(LLMError)
async def llm_exception_handler(request: Request, exc: LLMError):
    """LLM hatalarını 502 Bad Gateway olarak döndür."""
    logger.error(f"LLM Error on {request.method} {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_502_BAD_GATEWAY,
        content={"detail": f"LLM service error: {str(exc)}"}
    )

@app.exception_handler(JWTError)
async def jwt_exception_handler(request: Request, exc: JWTError):
    """JWT hatalarını 401 Unauthorized olarak döndür."""
    logger.warning(f"JWT Error on {request.method} {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={"detail": "Invalid or expired token"},
        headers={"WWW-Authenticate": "Bearer"}
    )

@app.exception_handler(InvalidId)
async def invalid_id_exception_handler(request: Request, exc: InvalidId):
    """Geçersiz ObjectId hatalarını 400 Bad Request olarak döndür."""
    logger.warning(f"Invalid ID on {request.method} {request.url.path}: {str(exc)}")
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={"detail": "Invalid ID format"}
    )

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Validation hatalarını logla ve standart format ile döndür."""
    logger.warning(f"Validation Error on {request.method} {request.url.path}: {exc.errors()}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"detail": exc.errors()}
    )

@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """HTTPException'ları logla ve döndür."""
    status_code = exc.status_code
    if status_code in (401, 403):
        logger.warning(f"Auth Error on {request.method} {request.url.path}: {exc.detail}")
    else:
        logger.info(f"HTTP {status_code} on {request.method} {request.url.path}: {exc.detail}")
    return JSONResponse(
        status_code=status_code,
        content={"detail": exc.detail}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Genel exception handler - DB ve diğer beklenmeyen hatalar için."""
    # Motor/PyMongo hatalarını yakala (genelde Exception'dan türer)
    error_msg = str(exc)
    error_type = type(exc).__name__
    
    # DB ile ilgili hatalar genelde şu kelimeleri içerir
    is_db_error = any(keyword in error_type.lower() or keyword in error_msg.lower() 
                     for keyword in ["mongo", "motor", "database", "connection", "timeout"])
    
    if is_db_error:
        logger.error(f"Database Error on {request.method} {request.url.path}: {error_type} - {error_msg}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "Database operation failed. Please try again later."}
        )
    else:
        logger.error(f"Unexpected Error on {request.method} {request.url.path}: {error_type} - {error_msg}", exc_info=True)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An unexpected error occurred. Please contact support."}
        )

# ==================== Logging Middleware ====================

@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Her request için method, path, user_id (varsa), status code logla."""
    start_time = datetime.now(timezone.utc)
    
    # Request bilgileri
    method = request.method
    path = request.url.path
    user_id = None
    
    # Token'dan user_id çıkarmaya çalış (hata olursa devam et)
    try:
        if "authorization" in request.headers:
            from app.core.security import decode_token
            auth_header = request.headers.get("authorization", "")
            if auth_header.startswith("Bearer "):
                token = auth_header.split(" ")[1]
                payload = decode_token(token)
                if payload and "sub" in payload:
                    user_id = payload["sub"]
    except Exception:
        pass  # Token yoksa veya geçersizse devam et
    
    # Request'i işle
    try:
        response = await call_next(request)
        status_code = response.status_code
    except Exception as e:
        # Exception handler tarafından yakalanacak, burada sadece logla
        status_code = 500
        raise
    
    # Log kaydı
    duration_ms = (datetime.now(timezone.utc) - start_time).total_seconds() * 1000
    log_msg = f"{method} {path} - Status: {status_code} - Duration: {duration_ms:.2f}ms"
    if user_id:
        log_msg += f" - User: {user_id}"
    
    if status_code >= 500:
        logger.error(log_msg)
    elif status_code >= 400:
        logger.warning(log_msg)
    else:
        logger.info(log_msg)
    
    return response

# ==================== Startup/Shutdown ====================

@app.on_event("startup")
async def startup():
    await init_db()

@app.on_event("shutdown")
async def shutdown():
    await close_db()

@app.get(
    "/health",
    summary="Health Check",
    description="API ve veritabanı bağlantı durumunu kontrol eder. Rate limit'ten muaf.",
    tags=["Health"],
)
async def health(db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Health check endpoint'i. API'nin çalışıp çalışmadığını ve MongoDB bağlantısını kontrol eder.
    """
    try:
        await db.list_collection_names()
        db_ok = True
    except Exception:
        db_ok = False
    return {
        "status": "ok",
        "time_utc": datetime.now(timezone.utc).isoformat(),
        "db": "connected" if db_ok else "disconnected",
    }

@app.get(
    "/debug/users",
    summary="Debug: List All Users",
    description="Tüm kullanıcıları listeler. Sadece DEBUG=true iken çalışır.",
    tags=["Debug"],
)
async def debug_users(db: AsyncIOMotorDatabase = Depends(get_db)):
    """
    Debug endpoint'i. Tüm kullanıcıları listeler. Production'da kapatılmalıdır.
    """
    if not DEBUG:
        raise HTTPException(status_code=404, detail="Not found")
    return [ {**u, "_id": str(u["_id"])} async for u in db["users"].find({}) ]

# Routers
app.include_router(auth_router)

app.include_router(project_router, prefix="/projects", tags=["Projects"])


app.include_router(task_router)  # prefix route dosyasında tam pathlerle verildi


app.include_router(ai_router)


