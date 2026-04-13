import pytest

from app.services.exporter import resolve_export_fields, resolve_export_filters


def test_export_policy_defaults_to_server_whitelist():
    fields = resolve_export_fields("audit_logs", [])
    assert fields == ["action_type", "actor_id", "entity_type", "id", "timestamp"]


def test_export_policy_rejects_unknown_fields():
    with pytest.raises(ValueError):
        resolve_export_fields("audit_logs", ["id", "raw_sql"])


def test_export_policy_rejects_unknown_filters():
    with pytest.raises(ValueError):
        resolve_export_filters("audit_logs", {"organization_id": "x"})


def test_users_export_policy_defaults():
    fields = resolve_export_fields("users", [])
    assert fields == ["created_at", "id", "is_active", "updated_at"]


def test_workflow_instances_export_policy_defaults():
    fields = resolve_export_fields("workflow_instances", [])
    assert fields == [
        "business_number",
        "created_at",
        "id",
        "status",
        "template_id",
        "updated_at",
    ]


def test_users_export_policy_rejects_unknown_field():
    with pytest.raises(ValueError):
        resolve_export_fields("users", ["id", "hashed_password"])
