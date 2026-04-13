from app.database.models import WorkflowIdempotencyKey, WorkflowInstance, BackupSnapshot, DataDictionaryEntry, MetricSnapshot, User


def test_workflow_idempotency_has_org_key_unique_constraint():
    constraint_names = {constraint.name for constraint in WorkflowIdempotencyKey.__table__.constraints}
    assert "uq_workflow_idempotency_org_key" in constraint_names


def test_workflow_instance_has_no_permanent_business_number_unique_constraint():
    constraint_names = {constraint.name for constraint in WorkflowInstance.__table__.constraints}
    assert "uq_workflow_instance_org_business_number" not in constraint_names


def test_backup_snapshot_has_daily_org_unique_constraint():
    constraint_names = {constraint.name for constraint in BackupSnapshot.__table__.constraints}
    assert "uq_backup_snapshot_org_date" in constraint_names


def test_data_dictionary_has_org_entity_field_unique_constraint():
    constraint_names = {constraint.name for constraint in DataDictionaryEntry.__table__.constraints}
    assert "uq_data_dictionary_org_entity_field" in constraint_names


def test_metric_snapshot_has_org_metric_date_unique_constraint():
    constraint_names = {constraint.name for constraint in MetricSnapshot.__table__.constraints}
    assert "uq_metric_snapshot_org_metric_date" in constraint_names


def test_user_has_org_scoped_username_unique_constraint():
    constraint_names = {constraint.name for constraint in User.__table__.constraints}
    assert "uq_users_org_username_lookup_hash" in constraint_names
