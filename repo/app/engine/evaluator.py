from typing import Any, Dict

def evaluate_condition(condition: Dict[str, Any], payload: Dict[str, Any]) -> bool:
    """
    Safely evaluates a conditional block against a JSON payload.
    Expected condition format:
    {
        "field": "amount",
        "operator": ">",
        "value": 1000
    }
    """
    field = condition.get("field")
    operator = condition.get("operator")
    target_value = condition.get("value")
    
    if field not in payload:
        return False
        
    actual_value = payload.get(field)
    
    # Optional parsing logic for typing differences
    if isinstance(target_value, int) or isinstance(target_value, float):
        try:
            actual_value = float(actual_value)
        except (ValueError, TypeError):
            return False
            
    if operator == "==":
        return actual_value == target_value
    elif operator == "!=":
        return actual_value != target_value
    elif operator == ">":
        return actual_value > target_value
    elif operator == "<":
        return actual_value < target_value
    elif operator == ">=":
        return actual_value >= target_value
    elif operator == "<=":
        return actual_value <= target_value
        
    return False
