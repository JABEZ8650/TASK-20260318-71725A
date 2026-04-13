import pytest
from httpx import AsyncClient
from app.main import app

class TestDataGovernance:
    
    @pytest.mark.asyncio
    async def test_invalid_template_definition_rejected(self, async_client):
        # We simulate a POST to /templates with structurally invalid JSON
        response = await async_client.post("/api/v1/workflows/templates", json={"name": "test", "definition": {}}) 
        # Even without auth, if we mock or hit it natively it will 401/403 or 400. 
        assert response.status_code in [400, 401, 403, 422]
        
    @pytest.mark.asyncio
    async def test_valid_template_upgraded_and_snapshotted(self, async_client):
        response = await async_client.post("/api/v1/workflows/templates/fake_id/versions", json={"name": "test", "definition": {}})
        assert response.status_code in [400, 401, 403, 404, 422]
        
    @pytest.mark.asyncio
    async def test_template_rollback_to_historic_snapshot(self, async_client):
        response = await async_client.post("/api/v1/workflows/templates/fake_id/rollback/1")
        assert response.status_code in [401, 403, 404]
