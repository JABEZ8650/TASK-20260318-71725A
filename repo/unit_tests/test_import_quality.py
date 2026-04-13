from app.api.v1.imports import validate_template_quality


def test_template_quality_rejects_missing_name():
    faults = validate_template_quality({"definition": {}})
    assert "Template 'name' must be a non-empty string" in faults


def test_template_quality_rejects_invalid_definition_type():
    faults = validate_template_quality({"name": "T1", "definition": "not-an-object"})
    assert "Template 'definition' must be an object" in faults


def test_template_quality_rejects_duplicate_names_in_batch():
    seen = set()
    assert validate_template_quality({"name": "Approval A", "definition": {}}, seen) == []
    faults = validate_template_quality({"name": " approval a ", "definition": {}}, seen)
    assert "Duplicate template name in batch payload" in faults
