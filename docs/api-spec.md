# MedOps Platform API Specification

## Runtime Reality (Important)

- This is a real backend API built with FastAPI.
- The system runs in Docker and uses PostgreSQL as the database.
- All operations are real HTTP endpoints.
- This document serves as the living contract for all API endpoints.

---

## Source of Truth

- Main entry point: `app/main.py`
- Routes: `app/api/v1/`
- Pydantic schemas (DTOs): `app/schemas/`
- SQLAlchemy models: `app/models/`
- Database & migrations: `app/db/`
- Core logic: `app/core/`
- Dependencies & security: `app/dependencies/`

---

## API Conventions

### Base URL
```
/api/v1
```

### Authentication
- JWT Bearer Token
- Header: `Authorization: Bearer <access_token>`
- Organization context is embedded in the token (active organization)

### Standard Response Format

**Success Response:**
```json
{
  "code": 200,
  "msg": "success",
  "data": {}
}
```

**Error Response:**
```json
{
  "code": 400,
  "msg": "Error message here"
}
```

### Common Query Parameters
- `organization_id` (implicit via token in most cases)
- `page`, `limit` for pagination
- `search` for text search

---

## Health Check
**GET** `/health`  
Status: Implemented  
Check if the API and database are healthy.

---

## Auth Module

**POST** `/auth/register`  
Register a new user.

**POST** `/auth/login`  
Login and receive JWT tokens.

**POST** `/auth/refresh`  
Refresh access token using refresh token.

**GET** `/auth/me`  
Get current user profile.

---

## Organization Module

**POST** `/organizations`  
Create a new organization.

**GET** `/organizations`  
List organizations user belongs to.

**GET** `/organizations/{org_id}`  
Get organization details.

**POST** `/organizations/{org_id}/join`  
Join an organization (if invite system is used).

---

## RBAC & Permissions

**GET** `/permissions`  
Get current user's permissions in active organization.

**GET** `/roles`  
List available roles.

**POST** `/roles`  
Create custom role (admin only).

---

## Workflow Module

**POST** `/workflows`  
Create a new workflow definition.

**GET** `/workflows`  
List workflows.

**GET** `/workflows/{workflow_id}`  
Get workflow details.

**POST** `/workflows/{workflow_id}/start`  
Start a new workflow instance (approval process).

**GET** `/workflows/instances`  
List workflow instances.

**GET** `/workflows/instances/{instance_id}`  
Get workflow instance status.

**POST** `/workflows/instances/{instance_id}/approve`  
Approve a step.

**POST** `/workflows/instances/{instance_id}/reject`  
Reject a step.

---

## Appointment / Resource Module (Business Objects)

**POST** `/appointments`  
Create appointment / resource.

**GET** `/appointments`  
List appointments with filtering.

**GET** `/appointments/{id}`  
Get single appointment.

**PATCH** `/appointments/{id}`  
Update appointment.

**DELETE** `/appointments/{id}`  
Delete / cancel appointment.

---

## Attachment Module

**POST** `/attachments`  
Upload file (with validation).

**GET** `/attachments/{file_id}`  
Download file (metadata + signed URL if using object storage).

---

## Audit & Logging

**GET** `/audit/logs`  
Get audit trail (admin/reviewer only).

---

## Analytics

**GET** `/analytics/dashboard`  
Get operational metric snapshots.

**GET** `/analytics/workflow-stats`  
Get workflow statistics.

---

## Export Module

**POST** `/exports`  
Request data export (async).

**GET** `/exports/{export_id}/status`  
Check export status.

**GET** `/exports/{export_id}/download`  
Download exported file.

---

## Error Codes

- `INVALID_CREDENTIALS`
- `USER_ALREADY_EXISTS`
- `ORGANIZATION_NOT_FOUND`
- `INSUFFICIENT_PERMISSIONS`
- `WORKFLOW_NOT_FOUND`
- `INVALID_TRANSITION`
- `SLA_VIOLATION`
- `FILE_TOO_LARGE`
- `INVALID_FILE_TYPE`
- `RESOURCE_NOT_FOUND`

---

## Database Contract (PostgreSQL)

Main tables include:
- users
- organizations
- user_organization
- roles
- permissions
- role_permissions
- workflows
- workflow_instances
- workflow_steps
- approvals
- appointments (resources)
- attachments
- audit_logs
- exports

All tables include `organization_id` for row-level isolation.

---

**Important Notes**
- This specification is living and will be updated as implementation progresses.
- All endpoints must return the standard response format.
- Every action that modifies data must create an audit log entry.
- Phase 0 and Phase 1 (Auth + Organization) are implemented and tested.

```