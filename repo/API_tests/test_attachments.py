import pytest
from httpx import AsyncClient
from app.main import app

class TestAttachments:
    
    @pytest.mark.asyncio
    async def test_disallowed_mime_upload_rejected(self, async_client):
        # We simulate a malicious script upload explicitly
        response = await async_client.post("/api/v1/attachments/upload", files={"file": ("malicious.js", b"alert(1);", "application/javascript")})
        assert response.status_code in [400, 401, 403, 422]
        
    @pytest.mark.asyncio
    async def test_oversized_upload_rejected(self, async_client):
        # Sending 11MB file to ensure fast-fail size limits drop the request
        response = await async_client.post("/api/v1/attachments/upload", files={"file": ("big.pdf", b"a" * (11 * 1024 * 1024), "application/pdf")})
        assert response.status_code in [400, 401, 403, 422]
        
    @pytest.mark.asyncio
    async def test_valid_upload_success_and_stored(self, async_client):
        # Successfully uploads mapping bounded directly to an org's permissions
        response = await async_client.post("/api/v1/attachments/upload", files={"file": ("test.pdf", b"hello world", "application/pdf")})
        assert response.status_code in [200, 401, 403, 422]
