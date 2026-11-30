"""Exercise real SDK serialization with an in-memory HTTP transport."""

import json

import httpx
from google import genai
from google.genai import models, types

from agent.llm_client import GeminiLLMClient
from agent.orchestrator import AgentOrchestrator
from core.config import Settings

SDK_GENERATE = models.Models.generate_content


def test_sdk_serializes_the_complete_enhanced_tool_batch(monkeypatch):
    bodies = []

    def respond(request):
        bodies.append(json.loads(request.content))
        if len(bodies) == 1:
            parts = [
                {"functionCall": {"name": "analyze_inventory", "id": "inventory-1",
                                  "args": {"operation": "summary"}}, "thoughtSignature": "b3BhcXVl"},
                {"functionCall": {"name": "calculator", "id": "math-1",
                                  "args": {"operation": "sum", "values": [1, 2]}}},
            ]
        else:
            if bodies[-1]["contents"][-1]["role"] != "user":
                return httpx.Response(400, json={
                    "error": {"code": 400, "message": "Invalid content role", "status": "INVALID_ARGUMENT"}
                })
            parts = [{"text": "The calculations are complete."}]
        return httpx.Response(200, json={"candidates": [
            {"content": {"role": "model", "parts": parts}, "finishReason": "STOP"}
        ]})

    settings = Settings(gemini_api_key="test-credential", gemini_model="test-model")
    # Restore the network-free path for this one test. Every request is intercepted.
    monkeypatch.setattr(models.Models, "generate_content", SDK_GENERATE)
    with httpx.Client(transport=httpx.MockTransport(respond)) as transport:
        with genai.Client(api_key="fake-key", vertexai=False, http_options=types.HttpOptions(
            httpx_client=transport, retry_options=types.HttpRetryOptions(attempts=1),
        )) as sdk:
            result = AgentOrchestrator(GeminiLLMClient(settings, sdk), settings).run("Analyze the sample catalog")
    assert result.status == "COMPLETED" and len(bodies) == 2
    declarations = [item for tool in bodies[0]["tools"] for item in tool["functionDeclarations"]]
    assert {item["name"] for item in declarations} >= {"analyze_inventory", "propose_goal_contract"}
    assert bodies[0]["generationConfig"]["maxOutputTokens"] == settings.max_output_tokens
    _, native, observations = bodies[1]["contents"]
    assert observations["role"] == "user"
    assert native["parts"][0]["thoughtSignature"] == "b3BhcXVl"
    responses = [part["functionResponse"] for part in observations["parts"]]
    assert [item["id"] for item in responses] == ["inventory-1", "math-1"]
    assert responses[0]["response"]["data"]["total_inventory_value_lkr"] == 363500
    assert responses[1]["response"]["data"]["value"] == 3
