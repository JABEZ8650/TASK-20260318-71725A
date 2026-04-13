"""Canonical roles and permissions for each organization (tenant)."""

from __future__ import annotations

import logging
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database.models import Permission, Role

logger = logging.getLogger(__name__)

BASELINE_PERMISSIONS: list[tuple[str, str]] = [
    ("*:*", "Global super-admin wildcard"),
    ("analytics:read", "Read analytics dashboards and metrics"),
    ("attachments:upload", "Upload and register business attachments"),
    ("audits:read", "Read audit logs"),
    ("exports:create", "Create and retrieve exports"),
    ("rbac:roles_write", "Create roles and map role permissions"),
    ("rbac:users_write", "Assign roles to users"),
    ("system:cron", "Run internal scheduled governance jobs"),
    ("workflow:approve", "Approve operational workflow tasks"),
    ("workflows:manage", "Manage workflow templates and governance data"),
    ("workflows:start", "Start workflow instances"),
]

CANONICAL_ROLES: list[tuple[str, str]] = [
    ("administrator", "System Administrator"),
    ("reviewer", "Approver / reviewer"),
    ("general_user", "General platform user"),
    ("auditor", "Read-only audit role"),
]

# Least-privilege defaults per seeded role name (administrator gets full baseline in code).
ROLE_PERMISSION_NAMES: dict[str, set[str] | None] = {
    "administrator": None,
    "reviewer": {
        "workflow:approve",
        "workflows:start",
        "workflows:manage",
        "attachments:upload",
        "analytics:read",
    },
    "general_user": {
        "workflows:start",
        "attachments:upload",
        "analytics:read",
    },
    "auditor": {
        "audits:read",
        "analytics:read",
        "exports:create",
    },
}


async def ensure_baseline_permissions(db: AsyncSession) -> dict[str, Permission]:
    """Ensure global Permission rows exist; return name -> Permission."""
    res = await db.execute(select(Permission))
    existing = {p.name: p for p in res.scalars().all()}
    for name, description in BASELINE_PERMISSIONS:
        if name not in existing:
            p = Permission(name=name, description=description)
            db.add(p)
            await db.flush()
            existing[name] = p
            logger.info("Created baseline permission: %s", name)
    return existing


async def ensure_canonical_roles_for_org(
    db: AsyncSession, organization_id: str, permissions_by_name: dict[str, Permission]
) -> dict[str, Role]:
    """
    Idempotently create the four canonical roles for an organization and attach
    default permission bundles.
    """
    created: dict[str, Role] = {}
    baseline_names = {name for name, _ in BASELINE_PERMISSIONS}

    for role_name, role_description in CANONICAL_ROLES:
        r_res = await db.execute(
            select(Role)
            .options(selectinload(Role.permissions))
            .where(Role.name == role_name, Role.organization_id == organization_id)
        )
        role_obj = r_res.scalar_one_or_none()
        if not role_obj:
            role_obj = Role(
                name=role_name,
                description=role_description,
                organization_id=organization_id,
            )
            db.add(role_obj)
            await db.flush()
            logger.info("Created role %s for org %s", role_name, organization_id)
            # New instances are not covered by the selectinload above; avoid lazy IO on .permissions.
            r_loaded = await db.execute(
                select(Role)
                .options(selectinload(Role.permissions))
                .where(Role.id == role_obj.id)
            )
            role_obj = r_loaded.scalar_one()

        want_names: Iterable[str]
        spec = ROLE_PERMISSION_NAMES.get(role_name)
        if spec is None:
            want_names = baseline_names
        else:
            want_names = spec

        have = {p.name for p in role_obj.permissions}
        for perm_name in want_names:
            if perm_name not in have:
                perm = permissions_by_name.get(perm_name)
                if perm:
                    role_obj.permissions.append(perm)
                    logger.info("Mapped permission %s to role %s", perm_name, role_name)
        created[role_name] = role_obj

    return created
