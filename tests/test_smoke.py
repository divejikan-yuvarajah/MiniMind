"""Offline smoke coverage for the Phase 1 application shell."""

from pathlib import Path

from streamlit.testing.v1 import AppTest


def test_foundation_renders_without_credentials(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)

    app_path = Path(__file__).resolve().parents[1] / "app.py"
    app = AppTest.from_file(app_path).run()

    assert not app.exception
    assert app.title[0].value == "MiniMind"
    assert app.subheader[0].value == "Agentic Intelligence Workspace"
    assert "agent has not yet been implemented" in app.info[0].value
