import pytest


class TestOrganizationsAPI:
    @pytest.mark.asyncio
    async def test_create_organization_requires_authentication(self, async_client):
        response = await async_client.post(
            "/api/v1/organizations",
            json={
                "name": "Unauth Org",
                "organization_code": "UNAUTH01",
            },
        )
        assert response.status_code == 401
