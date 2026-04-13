from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from app.api.deps import get_current_user
from app.database.session import get_db
from app.main import app


class FakeResult:
    def __init__(self, value=None, all_values=None):
        self._value = value
        self._all_values = all_values or []

    def scalar_one_or_none(self):
        return self._value

    def scalars(self):
        return self

    def all(self):
        return self._all_values


def _mock_user(role_name: str = "general_user", permissions: list[str] | None = None):
    if permissions is None:
        permissions = ["analytics:read"] if role_name == "general_user" else ["*:*"]
    permission_objs = [SimpleNamespace(name=p) for p in permissions]
    now = datetime.now(timezone.utc)
    return SimpleNamespace(
        id="u-1",
        username="user1",
        email="user@example.com",
        is_active=True,
        organization_id="org-a",
        failed_login_attempts=0,
        locked_until=None,
        created_at=now,
        updated_at=now,
        roles=[SimpleNamespace(name=role_name, permissions=permission_objs)],
    )


class EmptyInviteDb:
    async def execute(self, *_args, **_kwargs):
        return FakeResult(None)

    async def commit(self):
        return None

    def add(self, *_args, **_kwargs):
        return None


class MissingTemplateDb:
    async def execute(self, *_args, **_kwargs):
        return FakeResult(None)

    async def commit(self):
        return None

    def add(self, *_args, **_kwargs):
        return None


class MissingExportJobDb:
    async def execute(self, *_args, **_kwargs):
        return FakeResult(None)


class IdempotencyDb:
    def __init__(self):
        self.execute_count = 0
        self.instances = []
        self._template = SimpleNamespace(id="template-a", organization_id="org-a", is_active=True, definition={"nodes": {}})
        self._instance = SimpleNamespace(
            id="wf-1",
            template_id="template-a",
            organization_id="org-a",
            creator_id="u-1",
            business_number="ABC123",
            status="active",
            current_node_id="start",
            payload={},
        )

    async def execute(self, *_args, **_kwargs):
        self.execute_count += 1
        if self.execute_count == 1:
            return FakeResult(self._template)
        if self.execute_count == 2:
            return FakeResult(all_values=[])
        if self.execute_count == 3:
            return FakeResult(None)
        if self.execute_count == 4:
            return FakeResult(self._template)
        if self.execute_count == 5:
            return FakeResult(all_values=[])
        if self.execute_count == 6:
            return FakeResult(
                SimpleNamespace(
                    organization_id="org-a",
                    idempotency_key="ABC123",
                    workflow_instance_id=self._instance.id,
                    expires_at=datetime.max.replace(tzinfo=timezone.utc),
                )
            )
        if self.execute_count == 7:
            return FakeResult(self._instance)
        return FakeResult(None)

    async def delete(self, *_args, **_kwargs):
        return None

    async def commit(self):
        return None

    async def rollback(self):
        return None

    async def flush(self):
        return None

    async def refresh(self, obj):
        if getattr(obj, "id", None) is None:
            obj.id = self._instance.id

    def add(self, obj, *_args, **_kwargs):
        if hasattr(obj, "template_id") and hasattr(obj, "business_number"):
            obj.id = self._instance.id
        self.instances.append(obj)
        return None


@pytest.mark.asyncio
async def test_email_masking_for_non_admin(async_client):
    async def mock_current_user():
        return _mock_user("general_user")

    app.dependency_overrides[get_current_user] = mock_current_user
    response = await async_client.get("/api/v1/auth/me")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["email"] == "u***@example.com"


@pytest.mark.asyncio
async def test_email_visible_for_admin(async_client):
    async def mock_current_user():
        return _mock_user("administrator")

    app.dependency_overrides[get_current_user] = mock_current_user
    response = await async_client.get("/api/v1/auth/me")
    app.dependency_overrides.clear()

    assert response.status_code == 200
    assert response.json()["email"] == "user@example.com"


@pytest.mark.asyncio
async def test_join_org_requires_valid_invite_token(async_client):
    async def mock_current_user():
        return _mock_user("general_user")

    async def mock_get_db():
        yield EmptyInviteDb()

    app.dependency_overrides[get_current_user] = mock_current_user
    app.dependency_overrides[get_db] = mock_get_db
    response = await async_client.post("/api/v1/organizations/join", json={"invite_token": "invalid-token"})
    app.dependency_overrides.clear()

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_workflow_instance_rejects_template_from_other_org(async_client):
    async def mock_current_user():
        return _mock_user("administrator")

    async def mock_get_db():
        yield MissingTemplateDb()

    app.dependency_overrides[get_current_user] = mock_current_user
    app.dependency_overrides[get_db] = mock_get_db
    response = await async_client.post(
        "/api/v1/workflows/instances",
        json={"template_id": "template-b", "payload": {"x": 1}, "business_number": "BIZ-1"},
    )
    app.dependency_overrides.clear()

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_forbidden_without_permission_on_exports(async_client):
    async def mock_current_user():
        return _mock_user("general_user", permissions=["analytics:read"])

    async def mock_get_db():
        yield MissingExportJobDb()

    app.dependency_overrides[get_current_user] = mock_current_user
    app.dependency_overrides[get_db] = mock_get_db
    response = await async_client.post(
        "/api/v1/exports/",
        json={"entity_type": "audit_logs", "fields": ["id"], "filters": {}},
    )
    app.dependency_overrides.clear()

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_idempotency_same_request_returns_same_instance(async_client):
    from app.api.v1 import workflows as workflows_api

    async def mock_current_user():
        return _mock_user("reviewer", permissions=["workflows:start"])

    db = IdempotencyDb()

    async def mock_get_db():
        yield db

    original_runner = workflows_api.run_workflow

    async def noop_runner(_db, _instance_id):
        return None

    workflows_api.run_workflow = noop_runner
    app.dependency_overrides[get_current_user] = mock_current_user
    app.dependency_overrides[get_db] = mock_get_db
    first = await async_client.post(
        "/api/v1/workflows/instances",
        json={"template_id": "template-a", "payload": {}, "business_number": "ABC123"},
    )
    second = await async_client.post(
        "/api/v1/workflows/instances",
        json={"template_id": "template-a", "payload": {}, "business_number": "ABC123"},
    )
    app.dependency_overrides.clear()
    workflows_api.run_workflow = original_runner

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


@pytest.mark.asyncio
async def test_cross_tenant_export_job_access_blocked(async_client):
    async def mock_current_user():
        return _mock_user("administrator", permissions=["exports:create"])

    async def mock_get_db():
        yield MissingExportJobDb()

    app.dependency_overrides[get_current_user] = mock_current_user
    app.dependency_overrides[get_db] = mock_get_db
    response = await async_client.get("/api/v1/exports/job-other-org")
    app.dependency_overrides.clear()

    assert response.status_code == 404
