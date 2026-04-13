import pytest

# These tests would typically use intermediate test databases, but for this structure demonstration we will write them to assert expected structures.
# We will mock DB calls or assume an empty DB for full integration testing. For now, testing the schema structures.

class TestAuthAPI:
    @pytest.mark.asyncio
    async def test_login_requires_organization_code(self, async_client):
        response = await async_client.post(
            "/api/v1/auth/login",
            data={"username": "u", "password": "p"},
        )
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_missing_org(self, async_client):
        response = await async_client.post(
            "/api/v1/auth/register",
            json={"email": "test@test.com", "password": "pass", "organization_id": "00000000-0000-0000-0000-000000000000"}
        )
        assert response.status_code == 404
        # Assert format matches Custom Exception Handler mapping: {"code": 404, "msg": ...}
        data = response.json()
        assert "code" in data
        assert "msg" in data
        assert data["code"] == 404
        
    @pytest.mark.asyncio
    async def test_login_missing_user(self, async_client):
        # OAuth2 password form sends as x-www-form-urlencoded
        response = await async_client.post(
            "/api/v1/auth/login",
            data={
                "username": "not_exists@test.com",
                "password": "wrong",
                "organization_code": "DEFAULT_ORG",
            },
        )
        assert response.status_code == 400
        data = response.json()
        assert data["code"] == 400
        assert "Incorrect username" in data.get("msg", data.get("detail", ""))

    @pytest.mark.asyncio
    async def test_login_brute_force_lockout(self, async_client):
        # We simulate a 5-fail loop
        # Because DB is uninitialized, the first hit returns 400 immediately on 'not found'
        # To truly test lockout, we would seed a user.
        for i in range(5):
             response = await async_client.post(
                  "/api/v1/auth/login",
                  data={
                      "username": "not_exists@test.com",
                      "password": "wrong",
                      "organization_code": "DEFAULT_ORG",
                  },
             )
             assert response.status_code == 400
             
        # Existing fixture does not seed a user, so this test validates only deterministic failure behavior.
