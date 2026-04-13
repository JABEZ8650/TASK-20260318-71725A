import pytest
from app.core.config import Settings

def test_settings_load_from_env(monkeypatch):
    # Ensure no hardcoding by forcing env variables
    monkeypatch.setenv("PROJECT_NAME", "Test Rig")
    monkeypatch.setenv("API_V1_STR", "/test/v1")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://user:pass@localhost/db")
    monkeypatch.setenv("SYNC_DATABASE_URL", "postgresql://user:pass@localhost/db")
    
    settings = Settings()
    
    assert settings.PROJECT_NAME == "Test Rig"
    assert settings.DATABASE_URL == "postgresql+asyncpg://user:pass@localhost/db"

def test_request_validation_exception_format():
    # Verify our custom Section 3 exception formatting constraint
    from fastapi.exceptions import RequestValidationError
    from app.core.exceptions import validation_exception_handler
    from unittest.mock import AsyncMock
    import asyncio
    import json
    
    # Mocking a FastAPI Pydantic validation error
    m_errors = [{"loc": ("body", "username"), "msg": "field required", "type": "value_error.missing"}]
    exc = RequestValidationError(m_errors)
    
    response = asyncio.run(validation_exception_handler(AsyncMock(), exc))
    
    assert response.status_code == 422
    content = json.loads(response.body.decode())
    assert content["code"] == 422
    assert "Validation Error: field required" in content["msg"]
