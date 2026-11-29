"""Offline smoke coverage for the Phase 1 application shell."""

from pathlib import Path

from streamlit.testing.v1 import AppTest

from core.config import Settings


def test_foundation_renders_without_credentials(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr("core.config.load_settings", lambda: Settings())

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(app_path).run()

    assert not app.exception
    assert app.title[0].value == "MiniMind"
    assert app.subheader[0].value == "Agentic Intelligence Workspace"
    assert "autonomous agent is not yet implemented" in app.info[0].value
    assert "Gemini credentials or model missing" in app.warning[0].value
    assert app.button[0].disabled


def test_manual_tool_preview_executes_once(monkeypatch):
    monkeypatch.setattr("core.config.load_settings", lambda: Settings())
    app = AppTest.from_file(Path(__file__).resolve().parents[1] / "app.py").run()
    app.button[1].click().run()
    assert not app.exception
    result = app.session_state["tool_result"]
    assert result.ok and result.data == {"value": 500}
    app.run()
    assert app.session_state["tool_result"].execution_time_ms == result.execution_time_ms
