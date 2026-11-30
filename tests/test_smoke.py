"""Streamlit flows using the real orchestrator and a scripted SDK."""

from pathlib import Path
from unittest.mock import Mock

from google.genai import types
from streamlit.testing.v1 import AppTest

from agent.llm_client import GeminiLLMClient
from core.config import Settings
from core.exceptions import LLMServiceError
from ui.session_manager import STATE_KEY

APP = Path(__file__).resolve().parents[1] / "app.py"


def find(widgets, label):
    return next(widget for widget in widgets if widget.label == label)


def startup(monkeypatch, configured=False):
    settings = Settings(gemini_api_key="private-ui-test-key", gemini_model="test-model") if configured else Settings()
    sdk = Mock()
    monkeypatch.setattr("ui.layout.load_settings", lambda: settings)
    monkeypatch.setattr("ui.workspace.GeminiLLMClient", lambda settings: GeminiLLMClient(settings, sdk))
    return AppTest.from_file(APP, default_timeout=15).run(), sdk


def navigate(app, page):
    find(app.radio, "Navigation").set_value(page).run()


def sdk_response(*parts):
    return types.GenerateContentResponse(candidates=[
        types.Candidate(content=types.Content(role="model", parts=list(parts)), finish_reason="STOP")
    ])


def submit(app, goal):
    find(app.text_area, "Agent goal").input(goal).run()
    find(app.button, "Run agent").click().run()


def test_unconfigured_startup_example_and_navigation(monkeypatch):
    app, sdk = startup(monkeypatch)
    assert not app.exception
    assert "Intelligence Workspace" in [item.value for item in app.title]
    assert "GEMINI_API_KEY" in app.warning[0].value
    assert find(app.button, "Run agent").disabled
    find(app.selectbox, "Example goals").set_value("Inventory value").run()
    find(app.button, "Use example").click().run()
    assert "inventory value" in find(app.text_area, "Agent goal").value
    assert find(app.button, "Run agent").disabled
    for page in ("Run History", "Settings", "Tool Laboratory", "Workspace"):
        navigate(app, page)
        assert not app.exception
    sdk.models.generate_content.assert_not_called()


def test_manual_lab_uses_dispatcher(monkeypatch):
    app, sdk = startup(monkeypatch)
    navigate(app, "Tool Laboratory")
    find(app.button, "Execute tool").click().run()
    result = app.session_state["minimind.lab.calculator.result"]
    assert result.ok and result.data == {"value": 500}
    find(app.text_input, "Values (JSON array)").set_value("[true, 2]")
    find(app.button, "Execute tool").click().run()
    assert any("INVALID_ARGUMENTS" in item.value for item in app.error)
    navigate(app, "Settings")
    navigate(app, "Tool Laboratory")
    assert any("INVALID_ARGUMENTS" in item.value for item in app.error)
    sdk.models.generate_content.assert_not_called()


def test_recorded_run_artifact_history_replay_and_reset(monkeypatch):
    app, sdk = startup(monkeypatch, configured=True)
    assert find(app.button, "Run agent").disabled
    sdk.models.generate_content.side_effect = [
        sdk_response(types.Part(function_call=types.FunctionCall(
            name="generate_report", args={"title": "Inventory", "summary": "Fictional sample",
                                          "findings": ["Catalog reviewed"]}, id="report-1"),
            thought_signature=b"private-provider-marker")),
        sdk_response(types.Part(text="Report generated. ![pixel](https://example.invalid/pixel.png)")),
        sdk_response(types.Part(text="A second response.")),
    ]
    submit(app, "Generate a report")
    assert not app.exception
    session = app.session_state[STATE_KEY]
    run = session.current[-1].result
    assert run.status == "COMPLETED" and run.verification["status"] == "VERIFIED"
    assert run.artifacts[0].content == run.observations[0].data["markdown"]
    assert any(item.label == "Download report" for item in app.get("download_button"))
    assert any("Report generated" in item.value and "![" not in item.value for item in app.markdown)
    assert any("Tool succeeded" in item.label for item in app.expander)
    assert any(item.label == "Model requests" and item.value == "2 / 8" for item in app.metric)
    find(app.button, "Next").click().run()
    assert find(app.selectbox, "Jump to event").value == 2
    assert sdk.models.generate_content.call_count == 2
    submit(app, "A follow-up goal")
    navigate(app, "Run History")
    find(app.selectbox, "Inspect a run").set_value(run.run_id).run()
    assert not app.exception and len(session.runs) == 2
    assert any(item.label == "Download report" for item in app.get("download_button"))
    find(app.button, "Start new conversation").click().run()
    assert not session.current and len(session.runs) == 2 and not session.agent.history()
    navigate(app, "Settings")
    assert find(app.button, "Clear conversation and run history").disabled
    app.checkbox[0].check().run()
    find(app.button, "Clear conversation and run history").click().run()
    assert not session.runs and sdk.models.generate_content.call_count == 3


def test_failure_and_partial_states(monkeypatch):
    app, sdk = startup(monkeypatch, configured=True)
    sdk.models.generate_content.side_effect = LLMServiceError("private-ui-test-key")
    submit(app, "Check the inventory")
    assert any("Gemini request failed" in item.value for item in app.error)
    assert "private-ui-test-key" not in str(app)
    sdk.models.generate_content.side_effect = [
        sdk_response(types.Part(text="A report exists.")),
        sdk_response(types.Part(text="I could not generate a report.")),
    ]
    submit(app, "Generate a report")
    result = app.session_state[STATE_KEY].current[-1].result
    assert result.status == "LIMIT_REACHED" and result.error_code == "GOAL_UNVERIFIED"
    assert any("Task incomplete" in item.value for item in app.warning)
    assert not any(item.label == "Download report" for item in app.get("download_button"))
