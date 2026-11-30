"""Public display helpers, independent of provider-native conversation data."""

import re
from pathlib import PurePosixPath, PureWindowsPath

from observability.execution_trace import bounded_data

LABELS = {
    "RUN_STARTED": "Goal received",
    "LLM_REQUEST_STARTED": "Model request started",
    "LLM_RESPONSE_RECEIVED": "Model response received",
    "PLAN_PROPOSED": "Plan proposed",
    "PLAN_REVISED": "Plan revised",
    "TOOL_REQUESTED": "Tool requested",
    "TOOL_EXECUTION_STARTED": "Tool execution started",
    "TOOL_EXECUTION_COMPLETED": "Tool succeeded",
    "TOOL_EXECUTION_FAILED": "Tool failed",
    "OBSERVATION_ADDED": "Observations added",
    "GOAL_VERIFICATION": "Goal checked",
    "REPAIR_REQUESTED": "Repair requested",
    "RECOVERY_AVAILABLE": "Tool error returned for recovery",
    "ARTIFACT_CREATED": "Report generated",
    "RUN_COMPLETED": "Run completed",
    "RUN_FAILED": "Run failed",
    "LIMIT_REACHED": "Run stopped",
}


def label(value):
    return LABELS.get(value, value.replace("_", " ").capitalize())


def public_text(value, secret=""):
    if secret:
        value = value.replace(secret, "[redacted]")
    return re.sub(r"AIza[\w-]{20,}", "[redacted]", value)


def safe_markdown(value, secret=""):
    """Neutralize inline/reference resources while retaining Markdown structure."""
    return public_text(value, secret).replace("<", "&lt;").replace("[", "&#91;")


def event_details(event, secret):
    return bounded_data(event.data or {}, secret)


def valid_artifact(artifact, run_id, secret=""):
    name = artifact.filename
    return (
        artifact.run_id == run_id
        and artifact.mime_type == "text/markdown"
        and bool(re.fullmatch(r"[A-Za-z0-9_-]{1,100}\.md", name))
        and name == PurePosixPath(name).name == PureWindowsPath(name).name
        and 0 < artifact.size_bytes == len(artifact.content.encode("utf-8")) <= 80000
        and public_text(artifact.content, secret) == artifact.content
    )


def pipeline(events):
    kinds = {event.event_type for event in events}
    terminal = bool(kinds & {"RUN_COMPLETED", "RUN_FAILED", "LIMIT_REACHED"})
    stages = (
        ("Understand", "RUN_STARTED"), ("Plan", "PLAN_PROPOSED"),
        ("Decide", "LLM_RESPONSE_RECEIVED"), ("Act", "TOOL_EXECUTION_COMPLETED"),
        ("Observe", "OBSERVATION_ADDED"), ("Verify", "GOAL_VERIFICATION"),
        ("Complete", "RUN_COMPLETED"),
    )
    states = []
    for name, event in stages:
        state = "Completed" if event in kinds else "Skipped" if terminal else "Pending"
        if name == "Act" and "TOOL_EXECUTION_FAILED" in kinds:
            state = "Completed with errors" if event in kinds else "Failed"
        if name == "Complete":
            if "RUN_FAILED" in kinds:
                state = "Failed"
            elif "LIMIT_REACHED" in kinds:
                state = "Incomplete"
        states.append({"Stage": name, "State": state})
    return states
