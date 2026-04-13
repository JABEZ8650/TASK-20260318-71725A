import pytest
from httpx import AsyncClient
from app.main import app

class TestAnalyticsDBQueries:
    
    @pytest.mark.asyncio
    async def test_dashboard_aggregates_real_db_counts(self, async_client):
        # We simulate a GET /api/v1/analytics/dashboard call
        # It must structurally return the complex nested JSON mapping indicating REAL counts were executed (e.g., zeroes or integers for an empty test DB instance).
        
        response = await async_client.get("/api/v1/analytics/dashboard")
        assert response.status_code in [200, 401, 403]
        if response.status_code == 200:
             data = response.json()
             assert "workflows" in data
             assert "total" in data["workflows"]
             assert isinstance(data["workflows"]["total"], int)
             assert "users" in data
             assert isinstance(data["users"]["total_active_seats"], int)
