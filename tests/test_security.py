# tests/test_security.py
"""
Security modülü için unit testler: JWT ve password hashing.
"""
import pytest
from datetime import timedelta
from app.core.security import (
    get_password_hash,
    verify_password,
    create_access_token,
    decode_token,
)


class TestPasswordHashing:
    """Password hash ve doğrulama testleri."""
    
    def test_password_hash_and_verify(self):
        """Şifre hash'lenip doğru şekilde doğrulanabilmeli."""
        password = "test_password_123"
        hashed = get_password_hash(password)
        
        # Hash'lenmiş şifre orijinal şifre ile eşleşmemeli
        assert hashed != password
        assert len(hashed) > 50  # bcrypt hash uzunluğu
        
        # Doğru şifre doğrulanmalı
        assert verify_password(password, hashed) is True
        
        # Yanlış şifre doğrulanmamalı
        assert verify_password("wrong_password", hashed) is False
    
    def test_different_passwords_different_hashes(self):
        """Farklı şifreler farklı hash'ler üretmeli."""
        password1 = "password1"
        password2 = "password2"
        
        hash1 = get_password_hash(password1)
        hash2 = get_password_hash(password2)
        
        assert hash1 != hash2


class TestJWT:
    """JWT token oluşturma ve doğrulama testleri."""
    
    def test_create_and_decode_token(self):
        """Token oluşturulup doğru şekilde decode edilebilmeli."""
        user_id = "507f1f77bcf86cd799439011"
        data = {"sub": user_id}
        
        token = create_access_token(data)
        
        # Token string olmalı
        assert isinstance(token, str)
        assert len(token) > 20
        
        # Token decode edilebilmeli
        decoded = decode_token(token)
        assert decoded is not None
        assert decoded["sub"] == user_id
        assert "exp" in decoded  # Expiration time olmalı
    
    def test_decode_invalid_token(self):
        """Geçersiz token decode edilememeli."""
        invalid_token = "invalid.token.here"
        decoded = decode_token(invalid_token)
        assert decoded is None
    
    def test_token_with_custom_expiry(self):
        """Özel expiration time ile token oluşturulabilmeli."""
        user_id = "507f1f77bcf86cd799439011"
        data = {"sub": user_id}
        
        # 5 dakika expiration
        token = create_access_token(data, expires_minutes=5)
        decoded = decode_token(token)
        
        assert decoded is not None
        assert decoded["sub"] == user_id

