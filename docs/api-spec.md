# MedOps Platform API Specification

This document reflects the currently implemented endpoints.

## Source of Truth

- Main entry point: `repo/app/main.py`
- Route registry: `repo/app/api/v1/api.py`
- Routes: `repo/app/api/v1/`
- Schemas: `repo/app/schemas/`
- Models: `repo/app/database/models.py`
- Migrations: `repo/alembic/versions/`

## Base URL

- `/api/v1`

## Health

- `GET /health`

## Auth

- `POST /auth/register`
- `POST /auth/login` — form fields: `username`, `password`, `organization_code` (disambiguates the same username across organizations)
- `GET /auth/me`
- `POST /auth/logout`
- `POST /auth/forgot-password`
- `POST /auth/reset-password`

## Organizations

- `POST /organizations` — **requires** `Authorization: Bearer`; creates a tenant, moves the caller into it as administrator, returns `{ organization, access_token, token_type }` (use the new token for subsequent requests)
- `POST /organizations/join`
- `POST /organizations/{organization_id}/invites`

## Ops (sample)

- `POST /ops/approve` — query/body parameter `workflow_id`; requires `workflow:approve`

## RBAC

- `POST /rbac/permissions`
- `POST /rbac/roles`
- `POST /rbac/roles/{role_id}/permissions/{permission_id}`
- `POST /rbac/users/{user_id}/roles`

## Workflows

- `POST /workflows/templates`
- `POST /workflows/templates/{template_id}/versions`
- `POST /workflows/templates/{template_id}/rollback/{target_version}`
- `POST /workflows/instances`
- `POST /workflows/tasks/{task_id}/resolve`
- `POST /workflows/admin/check-slas`

## Attachments

- `POST /attachments/upload`
- `GET /attachments/{attachment_id}/download`

## Audits

- `GET /audits/`

## Analytics

- `GET /analytics/medical-ops`
- `GET /analytics/search`
- `GET /analytics/dashboard`

## Exports

Supported `entity_type` values (whitelist): `audit_logs`, `users`, `workflow_instances`.

- `POST /exports/`
- `GET /exports/{job_id}`
- `GET /exports/{job_id}/download`

## Imports / Governance

- `POST /imports/templates`
- `POST /imports/admin/governance/archive`
- `POST /imports/admin/imports/{batch_id}/retry`
- `POST /imports/admin/governance/backup`