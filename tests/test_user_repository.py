# tests/test_user_repository.py
"""
User repository için unit testler.
"""
import pytest
from app.db.user_repository import (
    create_user,
    get_user_by_email,
    get_user_by_id,
    verify_credentials,
)


@pytest.mark.asyncio
class TestUserRepository:
    """User repository CRUD işlemleri testleri."""
    
    async def test_create_user(self, test_db):
        """Yeni kullanıcı oluşturulabilmeli."""
        user_id = await create_user(
            test_db,
            email="test@example.com",
            password="testpass123",
            full_name="Test User"
        )
        
        assert user_id is not None
        assert isinstance(user_id, str)
        assert len(user_id) == 24  # MongoDB ObjectId length
    
    async def test_get_user_by_email(self, test_db):
        """Email ile kullanıcı bulunabilmeli."""
        # Kullanıcı oluştur
        user_id = await create_user(
            test_db,
            email="findme@example.com",
            password="pass123",
            full_name="Find Me"
        )
        
        # Email ile bul
        user = await get_user_by_email(test_db, "findme@example.com")
        
        assert user is not None
        assert user["email"] == "findme@example.com"
        assert user["full_name"] == "Find Me"
        assert str(user["_id"]) == user_id
    
    async def test_get_user_by_id(self, test_db):
        """ID ile kullanıcı bulunabilmeli."""
        # Kullanıcı oluştur
        user_id = await create_user(
            test_db,
            email="byid@example.com",
            password="pass123",
            full_name="By ID"
        )
        
        # ID ile bul
        user = await get_user_by_id(test_db, user_id)
        
        assert user is not None
        assert user["email"] == "byid@example.com"
        assert str(user["_id"]) == user_id
    
    async def test_verify_credentials_success(self, test_db):
        """Doğru şifre ile giriş başarılı olmalı."""
        # Kullanıcı oluştur
        await create_user(
            test_db,
            email="login@example.com",
            password="correct_password",
            full_name="Login User"
        )
        
        # Doğru şifre ile doğrula
        user = await verify_credentials(test_db, "login@example.com", "correct_password")
        
        assert user is not None
        assert user["email"] == "login@example.com"
    
    async def test_verify_credentials_wrong_password(self, test_db):
        """Yanlış şifre ile giriş başarısız olmalı."""
        # Kullanıcı oluştur
        await create_user(
            test_db,
            email="wrongpass@example.com",
            password="correct_password",
            full_name="Wrong Pass"
        )
        
        # Yanlış şifre ile doğrula
        user = await verify_credentials(test_db, "wrongpass@example.com", "wrong_password")
        
        assert user is None
    
    async def test_verify_credentials_nonexistent_user(self, test_db):
        """Var olmayan kullanıcı ile giriş başarısız olmalı."""
        user = await verify_credentials(test_db, "nonexistent@example.com", "any_password")
        assert user is None

