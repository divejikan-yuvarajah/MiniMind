"""Default tests must not call the live SDK."""

import pytest


@pytest.fixture(autouse=True)
def prevent_unintended_live_requests(request, monkeypatch):
    if request.node.get_closest_marker("integration"):
        return

    def blocked(*args, **kwargs):
        raise AssertionError("Live Gemini requests are forbidden in offline tests")

    monkeypatch.setattr("google.genai.models.Models.generate_content", blocked)
