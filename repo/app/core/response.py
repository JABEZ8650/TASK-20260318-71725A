from typing import Any

from app.database.models import User
from app.utils.desensitizer import mask_email, serialize_user


def _can_view_sensitive(current_user: Any) -> bool:
    roles = getattr(current_user, "roles", []) or []
    for role in roles:
        role_name = (getattr(role, "name", "") or "").lower()
        if role_name in {"administrator", "admin", "auditor"}:
            return True
        for permission in getattr(role, "permissions", []) or []:
            if getattr(permission, "name", "") in {"*:*", "users:read_sensitive"}:
                return True
    return False


def safe_response(data: Any, current_user: Any) -> Any:
    if isinstance(data, User):
        return serialize_user(data, current_user)
    if isinstance(data, list):
        return [safe_response(item, current_user) for item in data]
    if isinstance(data, dict):
        result: dict[str, Any] = {}
        for key, value in data.items():
            if key.lower().endswith("email") and isinstance(value, str) and not _can_view_sensitive(current_user):
                result[key] = mask_email(value)
            else:
                result[key] = safe_response(value, current_user)
        return result
    return data
