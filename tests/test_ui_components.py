"""Public rendering and session boundaries."""

from dataclasses import replace

from agent.state import GeneratedArtifact
from observability.execution_trace import ExecutionEvent
from ui.session_manager import WorkspaceSession
from ui.view_models import pipeline, safe_markdown, valid_artifact


def test_markdown_neutralizes_resource_embeds_and_keys():
    value = "## Table\n![image](https://example.invalid/p.png) <iframe src='x'> private-blah"
    rendered = safe_markdown(value, "private-blah")
    assert rendered.startswith("## Table")
    assert "![" not in rendered and "<iframe" not in rendered
    assert "private-blah" not in rendered


def test_artifact_validation_preserves_original_download_data():
    content = "# Report\n\nFictional catalog.\n"
    artifact = GeneratedArtifact("artifact", "run-a", None, 0, "report.md", "text/markdown", content,
                                 len(content.encode("utf-8")))
    assert valid_artifact(artifact, "run-a") and artifact.content == content
    assert not valid_artifact(artifact, "run-b")
    assert not valid_artifact(replace(artifact, filename="../report.md"), "run-a")
    assert not valid_artifact(replace(artifact, size_bytes=1), "run-a")
    assert not valid_artifact(artifact, "run-a", "catalog")


def test_stage_summary_skips_absent_activity():
    event_names = ["RUN_STARTED", "LLM_RESPONSE_RECEIVED", "RUN_COMPLETED"]
    events = [ExecutionEvent(run_id="r", sequence=index, elapsed_ms=index, event_type=name,
                             iteration=1, status="COMPLETED") for index, name in enumerate(event_names, 1)]
    states = {item["Stage"]: item["State"] for item in pipeline(events)}
    assert states["Plan"] == "Skipped" and states["Act"] == "Skipped"
    assert states["Complete"] == "Completed"


def test_session_instances_are_isolated():
    first, second = WorkspaceSession(), WorkspaceSession()
    first.agent.chat.append({"role": "user", "content": "private goal"})
    first.current_ids.append("run-a")
    first.connection["model"] = "Response received"
    assert not second.agent.chat and not second.current_ids and not second.connection
