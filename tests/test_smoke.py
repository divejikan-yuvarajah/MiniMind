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
    assert "agent and local tools are not yet implemented" in app.info[0].value
    assert "Gemini credentials or model missing" in app.warning[0].value
    assert app.button[0].disabled
