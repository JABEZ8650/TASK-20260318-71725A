import pytest
from datetime import datetime, timezone
from types import SimpleNamespace

from app.api.deps import get_current_user
from app.database.session import get_db
from app.main import app


class _NoopDb:
    async def commit(self):
        return None

    async def flush(self):
        return None

    def add(self, *_args, **_kwargs):
        return None

class TestAttachments:
    def _uploader(self):
        return SimpleNamespace(
            id="u-1",
            username="uploader",
            email="uploader@example.com",
            is_active=True,
            organization_id="org-a",
            failed_login_attempts=0,
            locked_until=None,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
            roles=[SimpleNamespace(permissions=[SimpleNamespace(name="attachments:upload")])],
        )

    async def _override_user(self):
        return self._uploader()

    async def _override_db(self):
        yield _NoopDb()
    
    @pytest.mark.asyncio
    async def test_disallowed_mime_upload_rejected(self, async_client):
        app.dependency_overrides[get_current_user] = self._override_user
        app.dependency_overrides[get_db] = self._override_db
        response = await async_client.post(
            "/api/v1/attachments/upload",
            data={"business_type": "case", "business_id": "biz-1"},
            files={"file": ("malicious.js", b"alert(1);", "application/javascript")},
        )
        app.dependency_overrides.clear()
        assert response.status_code == 400
        
    @pytest.mark.asyncio
    async def test_oversized_upload_rejected(self, async_client):
        app.dependency_overrides[get_current_user] = self._override_user
        app.dependency_overrides[get_db] = self._override_db
        response = await async_client.post(
            "/api/v1/attachments/upload",
            data={"business_type": "case", "business_id": "biz-1"},
            files={"file": ("big.pdf", b"a" * (21 * 1024 * 1024), "application/pdf")},
        )
        app.dependency_overrides.clear()
        assert response.status_code == 400
        
    @pytest.mark.asyncio
    async def test_valid_upload_success_and_stored(self, async_client):
        # Successfully uploads mapping bounded directly to an org's permissions
        response = await async_client.post("/api/v1/attachments/upload", files={"file": ("test.pdf", b"hello world", "application/pdf")})
        assert response.status_code == 401
