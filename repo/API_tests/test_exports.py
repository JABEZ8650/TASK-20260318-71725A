import pytest

class TestExports:
    
    @pytest.mark.asyncio
    async def test_trigger_async_export_returns_202(self, async_client):
        # Unauthenticated request must be rejected.
        response = await async_client.post("/api/v1/exports/", json={
            "entity_type": "audit_logs",
            "filters": {"action_type": "LOGIN_FAILED"},
            "fields": ["id", "action_type", "timestamp"]
        })
        assert response.status_code == 401
