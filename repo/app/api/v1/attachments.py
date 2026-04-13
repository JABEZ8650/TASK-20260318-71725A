import os
import uuid
import aiofiles
from typing import Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.core.config import settings
from app.database.session import get_db
from app.database.models import User, Attachment
from app.schemas.attachment import AttachmentResponse
from app.api.deps import RequirePermission, get_current_user
from app.services.audit import log_audit_event

router = APIRouter()

# Ensure the completely isolated bounded storage directory exists (natively handled by Docker compose Volumes usually, but safe to os.makedirs)
os.makedirs(settings.STORAGE_BASE_PATH, exist_ok=True)

@router.post("/upload", response_model=AttachmentResponse)
async def upload_attachment(
    file: UploadFile = File(...),
    business_type: str = Form(...),
    business_id: str = Form(...),
    db: AsyncSession = Depends(get_db),
    # Require generic system permission, or modify to fit specific workflows later
    current_user: User = Depends(RequirePermission("attachments:upload")) 
) -> Any:
    
    # MIME Verification (strict array checking, avoiding extensions mapping hacks)
    if file.content_type not in settings.ALLOWED_MIME_TYPES:
        await log_audit_event(
             db, "ATTACHMENT_REJECTED", "UploadFile", actor_id=current_user.id, 
             organization_id=current_user.organization_id, 
             details={"reason": "Invalid MIME type", "provided": file.content_type}
        )
        raise HTTPException(status_code=400, detail="File type not allowed.")
        
    # Read the file via chunks mapping the stream directly bounding size
    import hashlib
    file_extractor_hash = hashlib.sha256()
    size_bytes = 0
    chunk_size = 1024 * 1024 # 1MB bounds mapping iterative read lengths
    
    temp_disk_filename = f"tmp_{uuid.uuid4().hex}"
    temp_path = os.path.join(settings.STORAGE_BASE_PATH, temp_disk_filename)
    
    try:
        async with aiofiles.open(temp_path, 'wb') as tmp_file:
             while True:
                  chunk = await file.read(chunk_size)
                  if not chunk:
                       break
                  size_bytes += len(chunk)
                  if size_bytes > settings.MAX_FILE_SIZE_BYTES:
                       raise HTTPException(status_code=400, detail="File size exceeds maximum constraint limits.")
                  file_extractor_hash.update(chunk)
                  await tmp_file.write(chunk)
                  
        file_hash = file_extractor_hash.hexdigest()
        
        # Deduplication scoped to this organization (avoids cross-tenant blob reuse)
        dupe_res = await db.execute(
            select(Attachment).where(
                Attachment.file_hash == file_hash,
                Attachment.organization_id == current_user.organization_id,
            )
        )
        existing_attachment = dupe_res.scalar_one_or_none()
        
        safe_disk_filename = os.path.basename(existing_attachment.storage_path) if existing_attachment else None
        if existing_attachment:
             physical_path = existing_attachment.storage_path
             if os.path.exists(temp_path):
                 os.remove(temp_path)
        else:
             safe_disk_filename = f"{uuid.uuid4().hex}_{file.filename.replace(' ', '_')}"
             physical_path = os.path.join(settings.STORAGE_BASE_PATH, safe_disk_filename)
             os.rename(temp_path, physical_path)
             
    except Exception as e:
         if os.path.exists(temp_path):
             os.remove(temp_path)
         if isinstance(e, HTTPException):
              raise e
         raise HTTPException(status_code=500, detail="Attachment processing failed.")
         
    # Append safe meta definitions to strict model layer
    attachment = Attachment(
        filename=file.filename,
        content_type=file.content_type,
        size_bytes=size_bytes,
        file_hash=file_hash,
        storage_path=physical_path,
        organization_id=current_user.organization_id,
        uploader_id=current_user.id,
        business_type=business_type,
        business_id=business_id
    )
    db.add(attachment)
    await db.commit()
    
    await log_audit_event(
        db, "ATTACHMENT_UPLOADED", "Attachment", actor_id=current_user.id, 
        organization_id=current_user.organization_id, entity_id=attachment.id,
        details={"bytes": size_bytes, "disk_path_hash": safe_disk_filename}
    )
    
    return attachment
    
@router.get("/{attachment_id}/download", response_class=FileResponse)
async def download_attachment(
    attachment_id: str,
    business_type: str = Query(...),
    business_id: str = Query(...),
    db: AsyncSession = Depends(get_db),
    # Strict boundary scope reading directly into context limits
    current_user: User = Depends(get_current_user)
) -> Any:
    
    # Execute explicit DB retrieval bounded by mapped tenant isolation.
    # Prevents an attacker guessing the Attachment ID belonging to another org's storage mappings.
    result = await db.execute(select(Attachment).where(
        Attachment.id == attachment_id, 
        Attachment.organization_id == current_user.organization_id,
        Attachment.business_type == business_type,
        Attachment.business_id == business_id,
    ))
    attachment = result.scalar_one_or_none()
    
    if not attachment:
         raise HTTPException(status_code=404, detail="Attachment not mapped within this organization.")
         
    if not os.path.exists(attachment.storage_path):
         raise HTTPException(status_code=500, detail="Physical artifact disconnected from metadata mappings.")
         
    await log_audit_event(
        db, "ATTACHMENT_DOWNLOADED", "Attachment", actor_id=current_user.id, 
        organization_id=current_user.organization_id, entity_id=attachment.id
    )
         
    return FileResponse(
        path=attachment.storage_path, 
        media_type=attachment.content_type, 
        filename=attachment.filename
    )
