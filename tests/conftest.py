# tests/conftest.py
"""
Pytest configuration ve shared fixtures.
"""
import pytest
from motor.motor_asyncio import AsyncIOMotorClient
from app.core.config import MONGO_URI, MONGO_DB_NAME


@pytest.fixture
async def test_db():
    """
    Test için ayrı bir MongoDB database oluşturur.
    Test sonunda temizlenir.
    """
    test_db_name = f"{MONGO_DB_NAME}_test"
    client = AsyncIOMotorClient(MONGO_URI)
    db = client[test_db_name]
    
    # Test database'ini temizle
    await db.drop_collection("users")
    await db.drop_collection("projects")
    await db.drop_collection("tasks")
    
    yield db
    
    # Test sonunda temizle
    await db.drop_collection("users")
    await db.drop_collection("projects")
    await db.drop_collection("tasks")
    client.close()

