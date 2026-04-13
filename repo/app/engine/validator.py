def validate_workflow_definition(definition: dict) -> list[str]:
    """
    Explicitly checks structural formatting of Data Governance models.
    Returns an array of explicit constraint failure strings cleanly or empty list.
    """
    errors = []
    
    nodes = definition.get("nodes")
    if not nodes or not isinstance(nodes, dict):
         errors.append("Definition strictly requires a 'nodes' mapping dictionary.")
         return errors
         
    if "start" not in nodes:
         errors.append("Validation strictly requires a 'start' trigger node mapping.")
         
    has_end = False
    
    for key, node in nodes.items():
         node_type = node.get("type")
         if not node_type:
             errors.append(f"Node '{key}' is distinctly missing a explicit 'type' string.")
             continue
             
         if node_type == "start":
             if "next" not in node:
                  errors.append(f"Start node '{key}' structurally lacks 'next' traversal transition.")
                  
         elif node_type == "condition":
             if "condition" not in node or not isinstance(node["condition"], dict):
                  errors.append(f"Condition node '{key}' structurally lacks valid 'condition' mapping.")
             else:
                  cond = node["condition"]
                  if "field" not in cond or "operator" not in cond or "value" not in cond:
                      errors.append(f"Condition inside node '{key}' fails exactly mapping '[field, operator, value]' primitives.")
             if "on_true" not in node or "on_false" not in node:
                  errors.append(f"Condition node '{key}' natively requires strictly mapped 'on_true' and 'on_false' paths.")
                  
         elif node_type == "task":
            if "role_name" not in node and "role_names" not in node:
                 errors.append(f"Task node '{key}' must define 'role_name' or 'role_names'.")
            approval_mode = node.get("approval_mode", "single")
            if approval_mode not in {"single", "parallel", "joint"}:
                 errors.append(f"Task node '{key}' has unsupported approval_mode '{approval_mode}'.")
                  
         elif node_type == "end":
             has_end = True
             
    if not has_end:
         errors.append("Workflow templates strictly enforce bounding resolution exactly resolving to an 'end' node type.")
         
    return errors
