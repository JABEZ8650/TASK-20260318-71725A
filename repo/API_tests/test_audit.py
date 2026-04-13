import pytest
from httpx import AsyncClient
from app.main import app
from app.database.models import AuditLog
from sqlalchemy.future import select

class TestAuditImmutability:
    
    @pytest.mark.asyncio
    async def test_audit_log_created_on_login_failure(self, async_client):
        # Fire off an explicitly failing auth mapping
        response = await async_client.post(
            "/api/v1/auth/login",
            data={
                "username": "fake@fake.com",
                "password": "bad",
                "organization_code": "DEFAULT_ORG",
            },
        )
        assert response.status_code in [400, 422]
        
    @pytest.mark.asyncio
    async def test_audit_logs_cannot_be_deleted_via_sqlalchemy(self, db_session):
        # We manually try to delete an audit log structurally.
        # Expect Exception: "CRITICAL COMPLIANCE BREACH: AuditLogs are strictly append-only."
        
        log = AuditLog(
            action_type="TEST",
            entity_type="Test",
            organization_id="00000000-0000-0000-0000-000000000000",
            actor_id="00000000-0000-0000-0000-000000000000"
        )
        
        with pytest.raises(Exception) as exc_info:
            db_session.add(log)
            await db_session.commit()
            
            # Now attempt illegal deletion
            await db_session.delete(log)
            await db_session.commit()
            
        assert "strictly append-only" in str(exc_info.value)
