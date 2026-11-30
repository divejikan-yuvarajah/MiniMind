"""Read-only export of the recorded run and explicit evidence relationships."""

import json


def execution_graph(result):
    nodes = [{"id": result.run_id, "kind": "run"}]
    edges = []
    producers = {}
    for event in result.trace:
        nodes.append({"id": event.event_id, "kind": event.event_type})
        edges.append({"from": result.run_id, "to": event.event_id, "kind": "recorded"})
        if (event.data or {}).get("evidence_id") and event.event_type.startswith("TOOL_EXECUTION_"):
            producers[event.data["evidence_id"]] = event.event_id
    ids = {item.get("evidence_id") for item in result.evidence} - {None}
    for item in result.evidence:
        evidence_id = item.get("evidence_id")
        if evidence_id not in ids:
            continue
        nodes.append({"id": evidence_id, "kind": item["kind"]})
        if evidence_id in producers:
            edges.append({"from": producers[evidence_id], "to": evidence_id, "kind": "produced"})
        edges.extend({"from": parent, "to": evidence_id, "kind": "referenced"}
                     for parent in item.get("parents", ()) if parent in ids)
    return {"nodes": nodes, "edges": edges}


def replay_json(result):
    events = []
    for event in result.trace:
        entry = event.model_dump(mode="json", exclude={"data"})
        entry["references"] = {
            key: value for key, value in (event.data or {}).items()
            if key in {"evidence_id", "code", "count"}
        }
        events.append(entry)
    return json.dumps({
        "run_id": result.run_id, "status": result.status, "reason": result.termination_reason,
        "metrics": result.metrics.model_dump(), "verification": result.verification,
        "events": events, "graph": execution_graph(result),
    }, indent=2, allow_nan=False)
