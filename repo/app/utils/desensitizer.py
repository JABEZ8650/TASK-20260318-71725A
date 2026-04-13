from typing import Any


def mask_email(email: str) -> str:
    if "@" not in email:
        return "***"
    name, domain = email.split("@", 1)
    visible = name[0] if name else "*"
    return f"{visible}***@{domain}"


def _has_sensitive_access(user: Any) -> bool:
    roles = getattr(user, "roles", []) or []
    for role in roles:
        role_name = (getattr(role, "name", "") or "").lower()
        if role_name in {"administrator", "admin", "auditor"}:
            return True
        for permission in getattr(role, "permissions", []) or []:
            permission_name = getattr(permission, "name", "")
            if permission_name in {"*:*", "users:read_sensitive"}:
                return True
    return False


def serialize_user(user: Any, viewer: Any) -> dict[str, Any]:
    can_see_sensitive = _has_sensitive_access(viewer)
    raw_email = getattr(user, "email", "")
    return {
        "id": user.id,
        "username": user.username,
        "email": raw_email if can_see_sensitive else mask_email(raw_email),
        "is_active": user.is_active,
        "organization_id": user.organization_id,
        "failed_login_attempts": getattr(user, "failed_login_attempts", 0),
        "locked_until": getattr(user, "locked_until", None),
        "created_at": user.created_at,
        "updated_at": user.updated_at,
    }
