"""Normalized Gemini output plus opaque provider content for continuation."""

from dataclasses import dataclass, field
from typing import Any

from google.genai import types


@dataclass(frozen=True)
class FunctionCallRequest:
    name: str
    arguments: dict[str, Any]
    call_id: str | None = None


@dataclass(frozen=True)
class LLMUsage:
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None


@dataclass(frozen=True)
class LLMResponse:
    text: str | None
    model: str
    latency_ms: float
    provider_content: types.Content = field(repr=False)
    function_calls: list[FunctionCallRequest] = field(default_factory=list)
    usage: LLMUsage | None = None
    finish_reason: str | None = None
