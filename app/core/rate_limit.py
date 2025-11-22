# app/core/rate_limit.py
"""
Rate limiting middleware - IP bazlı istek sınırlama.
"""
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from fastapi import Request, HTTPException, status
from typing import Dict, Tuple
import logging

logger = logging.getLogger(__name__)

# IP bazlı rate limit storage (in-memory, production'da Redis kullanılabilir)
_rate_limit_store: Dict[str, Tuple[int, datetime]] = defaultdict(lambda: (0, datetime.now(timezone.utc)))


def get_client_ip(request: Request) -> str:
    """Client IP adresini alır (proxy/load balancer arkasında çalışıyorsa X-Forwarded-For header'ını kontrol eder)."""
    if "x-forwarded-for" in request.headers:
        return request.headers["x-forwarded-for"].split(",")[0].strip()
    if "x-real-ip" in request.headers:
        return request.headers["x-real-ip"]
    if request.client:
        return request.client.host
    return "unknown"


async def rate_limit_middleware(request: Request, call_next):
    """
    IP bazlı rate limiting middleware.
    Varsayılan: 100 istek/dakika per IP.
    Health endpoint'i rate limit'ten muaf.
    """
    # Health endpoint'i rate limit'ten muaf tut
    if request.url.path in ["/health", "/docs", "/openapi.json", "/redoc"]:
        return await call_next(request)
    
    client_ip = get_client_ip(request)
    now = datetime.now(timezone.utc)
    
    # Rate limit ayarları (config'den alınabilir)
    MAX_REQUESTS = 100  # dakika başına maksimum istek
    WINDOW_SECONDS = 60  # zaman penceresi (saniye)
    
    count, window_start = _rate_limit_store[client_ip]
    
    # Zaman penceresi geçmişse sıfırla
    if (now - window_start).total_seconds() > WINDOW_SECONDS:
        count = 0
        window_start = now
    
    # Limit aşıldı mı?
    if count >= MAX_REQUESTS:
        logger.warning(f"Rate limit exceeded for IP: {client_ip} ({count}/{MAX_REQUESTS} requests)")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Rate limit exceeded. Maximum {MAX_REQUESTS} requests per {WINDOW_SECONDS} seconds.",
            headers={"Retry-After": str(WINDOW_SECONDS)},
        )
    
    # İsteği say
    _rate_limit_store[client_ip] = (count + 1, window_start)
    
    # Eski kayıtları temizle (memory leak önleme)
    if len(_rate_limit_store) > 10000:
        cutoff = now - timedelta(seconds=WINDOW_SECONDS * 2)
        _rate_limit_store.clear()  # Basit temizlik (production'da daha iyi strateji gerekir)
    
    response = await call_next(request)
    return response

