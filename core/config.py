"""Typed local configuration with OS environment precedence."""

import os
from pathlib import Path
from typing import Literal, Mapping

from dotenv import dotenv_values
from pydantic import BaseModel, ConfigDict, Field, SecretStr, ValidationError, field_validator

from core.exceptions import ConfigurationError


class Settings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    gemini_api_key: SecretStr = SecretStr("")
    gemini_model: str = ""
    max_iterations: int = Field(default=8, gt=0)
    max_tool_calls: int = Field(default=12, gt=0)
    request_timeout_seconds: int = Field(default=30, gt=0)
    max_execution_seconds: int = Field(default=90, gt=0)
    max_run_tokens: int = Field(default=16000, gt=0, le=1000000)
    max_output_tokens: int = Field(default=2048, gt=0, le=8192)
    max_context_bytes: int = Field(default=64000, gt=0, le=300000)
    max_repair_rounds: int = Field(default=2, ge=0, le=5)
    default_agent_mode: Literal["fast", "balanced", "deep"] = "balanced"
    log_level: str = "INFO"
    app_env: str = "development"

    @field_validator("log_level")
    @classmethod
    def valid_log_level(cls, value: str) -> str:
        normalized = value.upper()
        if normalized not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError("must be a standard Python logging level")
        return normalized

    @property
    def is_ready(self) -> bool:
        return bool(self.gemini_api_key.get_secret_value().strip() and self.gemini_model.strip())

    def require_api_ready(self) -> None:
        missing = []
        if not self.gemini_api_key.get_secret_value().strip():
            missing.append("GEMINI_API_KEY")
        if not self.gemini_model.strip():
            missing.append("GEMINI_MODEL")
        if missing:
            raise ConfigurationError("Configure " + " and ".join(missing) + " before sending a Gemini request.")


def load_settings(
    env: Mapping[str, str] | None = None, dotenv_path: Path | None = None
) -> Settings:
    """Read .env without changing process environment; explicit env wins."""
    path = dotenv_path or Path(__file__).resolve().parents[1] / ".env"
    values = {key: value for key, value in dotenv_values(path).items() if value is not None}
    values.update(dict(os.environ if env is None else env))
    keys = Settings.model_fields.keys()
    data = {key: values[key.upper()] for key in keys if key.upper() in values}
    try:
        return Settings.model_validate(data)
    except ValidationError as exc:
        names = ", ".join(".".join(map(str, error["loc"])) for error in exc.errors())
        raise ConfigurationError(f"Invalid configuration: {names}.") from None
