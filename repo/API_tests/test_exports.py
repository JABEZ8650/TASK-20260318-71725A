import pytest
from httpx import AsyncClient
from app.main import app
import asyncio

class TestExports:
    
    @pytest.mark.asyncio
    async def test_trigger_async_export_returns_202(self, async_client):
        # Fire off an explicitly failing auth mapping
        response = await async_client.post("/api/v1/exports/", json={
            "entity_type": "audit_logs",
            "filters": {"action_type": "LOGIN_FAILED"},
            "fields": ["id", "action_type", "timestamp"]
        })
        
        # Validates that we don't freeze and instead return quick BackgroundTask Queue mappings
        assert response.status_code == 202
        
        data = response.json()
        assert "id" in data
        assert data["status"] == "pending"
        
        job_id = data["id"]
        
        # In a generic local test block, wait marginally for BG thread completion artificially for assertions
        await asyncio.sleep(0.5)
        
        status_res = await async_client.get(f"/api/v1/exports/{job_id}")
        assert status_res.status_code == 200
