from pathlib import Path

import pytest

from core.config import load_settings
from core.exceptions import ConfigurationError


def test_defaults_and_missing_credentials(tmp_path: Path):
    settings = load_settings(env={}, dotenv_path=tmp_path / "missing")
    assert settings.max_iterations == 8
    assert settings.max_tool_calls == 12
    assert settings.request_timeout_seconds == 30
    assert settings.max_execution_seconds == 90
    assert not settings.is_ready
    with pytest.raises(ConfigurationError, match="GEMINI_API_KEY and GEMINI_MODEL"):
        settings.require_api_ready()


def test_env_precedes_dotenv_and_secret_is_hidden(tmp_path: Path):
    path = tmp_path / ".env"
    path.write_text("GEMINI_API_KEY=file-secret\nGEMINI_MODEL=file-model\n", encoding="utf-8")
    settings = load_settings(env={"GEMINI_API_KEY": "os-secret"}, dotenv_path=path)
    assert settings.gemini_api_key.get_secret_value() == "os-secret"
    assert settings.gemini_model == "file-model"
    assert settings.is_ready
    assert "os-secret" not in repr(settings)
    settings.require_api_ready()


@pytest.mark.parametrize("name,value", [
    ("MAX_ITERATIONS", "0"), ("MAX_TOOL_CALLS", "-1"),
    ("REQUEST_TIMEOUT_SECONDS", "abc"), ("REQUEST_TIMEOUT_SECONDS", "0"),
    ("MAX_EXECUTION_SECONDS", "0"), ("LOG_LEVEL", "VERBOSE"),
])
def test_invalid_configuration(tmp_path: Path, name: str, value: str):
    with pytest.raises(ConfigurationError, match="Invalid configuration"):
        load_settings(env={name: value}, dotenv_path=tmp_path / "missing")
