import pytest
from httpx import AsyncClient
from app.main import app
from app.database.session import AsyncSessionLocal


@pytest.fixture
async def async_client():
    async with AsyncClient(app=app, base_url="https://test") as client:
        yield client


@pytest.fixture
async def db_session():
    async with AsyncSessionLocal() as session:
        yield session
