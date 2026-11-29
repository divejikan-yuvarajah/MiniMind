"""Explicitly opted-in live probes; no function is ever executed."""

import os

import pytest
from google.genai import types

from agent.llm_client import GeminiLLMClient
from core.config import load_settings


pytestmark = pytest.mark.integration


@pytest.fixture(scope="module")
def live_client():
    if os.getenv("MINIMIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set MINIMIND_RUN_LIVE_TESTS=1 to authorize live Gemini requests")
    settings = load_settings()
    if not settings.is_ready:
        pytest.skip("GEMINI_API_KEY and GEMINI_MODEL are required for live tests")
    client = GeminiLLMClient(settings)
    yield client
    client.close()


def test_real_text_response(live_client):
    result = live_client.generate(
        "Explain the difference between a traditional LLM chatbot and an AI agent in two concise sentences."
    )
    assert result.text
    assert result.model
    assert result.latency_ms >= 0


def test_real_function_call_request(live_client):
    calculator = types.FunctionDeclaration(
        name="calculator",
        description="Perform a mathematical operation on numeric values.",
        parameters=types.Schema(
            type="OBJECT",
            properties={
                "operation": types.Schema(type="STRING"),
                "values": types.Schema(type="ARRAY", items=types.Schema(type="NUMBER")),
            },
            required=["operation", "values"],
        ),
    )
    result = live_client.generate(
        "Use the available calculator function to calculate the sum of 125 and 375.",
        tools=[calculator],
    )
    assert any(call.name == "calculator" for call in result.function_calls)
