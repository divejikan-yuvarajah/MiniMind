from unittest.mock import Mock

import httpx
import pytest
from google.genai import errors, types

from agent.llm_client import GeminiLLMClient
from agent.system_prompt import SYSTEM_PROMPT
from core.config import Settings
from core.exceptions import LLMAuthenticationError, LLMRateLimitError, LLMResponseError, LLMServiceError, LLMTimeoutError


def response(*parts, usage=None, finish=types.FinishReason.STOP):
    return types.GenerateContentResponse(
        candidates=[types.Candidate(content=types.Content(role="model", parts=list(parts)), finish_reason=finish)],
        model_version="gemini-test",
        usage_metadata=usage,
    )


def client_with(raw):
    sdk = Mock()
    sdk.models.generate_content.return_value = raw
    return GeminiLLMClient(Settings(gemini_api_key="test-secret", gemini_model="gemini-test"), sdk), sdk


def test_text_and_request_configuration():
    client, sdk = client_with(response(types.Part(text="Hello"), usage=types.GenerateContentResponseUsageMetadata(prompt_token_count=2, candidates_token_count=3, total_token_count=5)))
    result = client.generate("Hi")
    assert result.text == "Hello"
    assert result.provider_content is sdk.models.generate_content.return_value.candidates[0].content
    assert result.usage.total_tokens == 5
    assert result.latency_ms >= 0
    kwargs = sdk.models.generate_content.call_args.kwargs
    assert kwargs["contents"] == "Hi"
    assert kwargs["config"].system_instruction == SYSTEM_PROMPT
    assert kwargs["config"].automatic_function_calling.disable is True
    client.close()
    sdk.close.assert_not_called()


def test_mixed_multiple_calls_preserve_original_parts():
    original = response(
        types.Part(text="Calculating"),
        types.Part(function_call=types.FunctionCall(name="calculator", args={"values": [125, 375]}, id="call-1"), thought_signature=b"opaque"),
        types.Part(function_call=types.FunctionCall(name="calculator", args={"values": [1, 2]})),
    )
    client, sdk = client_with(original)
    declaration = types.FunctionDeclaration(name="calculator", description="Calculate", parameters=types.Schema(type="OBJECT", properties={"values": types.Schema(type="ARRAY", items=types.Schema(type="NUMBER"))}))
    result = client.generate("Add", tools=[declaration])
    assert result.text == "Calculating"
    assert [call.name for call in result.function_calls] == ["calculator", "calculator"]
    assert result.function_calls[0].arguments == {"values": [125, 375]}
    assert result.function_calls[0].call_id == "call-1"
    assert result.function_calls[1].call_id is None
    assert result.provider_content is original.candidates[0].content
    assert result.provider_content.parts[1].thought_signature == b"opaque"
    assert result.usage is None
    config = sdk.models.generate_content.call_args.kwargs["config"]
    assert config.tool_config.function_calling_config.mode == "AUTO"
    assert config.automatic_function_calling.disable is True


def test_function_only_and_blocked_or_empty():
    client, sdk = client_with(response(types.Part(function_call=types.FunctionCall(name="calculator", args={"operation": "sum"}))))
    assert client.generate("sum").text is None
    sdk.models.generate_content.return_value = types.GenerateContentResponse(candidates=[])
    with pytest.raises(LLMResponseError):
        client.generate("empty")
    sdk.models.generate_content.return_value = response(types.Part(text="blocked"), finish=types.FinishReason.SAFETY)
    with pytest.raises(LLMResponseError):
        client.generate("blocked")


@pytest.mark.parametrize("failure,expected", [
    (errors.ClientError(401, "secret detail"), LLMAuthenticationError),
    (errors.ClientError(403, "secret detail"), LLMAuthenticationError),
    (errors.ClientError(429, "secret detail"), LLMRateLimitError),
    (errors.ServerError(503, "secret detail"), LLMServiceError),
    (httpx.ReadTimeout("secret detail"), LLMTimeoutError),
    (httpx.ConnectError("secret detail"), LLMServiceError),
])
def test_safe_error_mapping(failure, expected):
    client, sdk = client_with(None)
    sdk.models.generate_content.side_effect = failure
    with pytest.raises(expected) as caught:
        client.generate("Hi")
    assert "secret detail" not in str(caught.value)


def test_owned_sdk_uses_millisecond_timeout_and_one_attempt(monkeypatch):
    factory = Mock()
    monkeypatch.setattr("agent.llm_client.genai.Client", factory)
    client = GeminiLLMClient(Settings(gemini_api_key="test-secret", gemini_model="gemini-test", request_timeout_seconds=7))
    options = factory.call_args.kwargs["http_options"]
    assert options.timeout == 7000
    assert options.retry_options.attempts == 1
    client.close()
    factory.return_value.close.assert_called_once()


def test_remaining_deadline_overrides_request_timeout():
    client, sdk = client_with(response(types.Part(text="Hello")))
    client.generate("Hi", timeout_seconds=0.25)
    options = sdk.models.generate_content.call_args.kwargs["config"].http_options
    assert options.timeout == 250 and options.retry_options.attempts == 1


def test_rejected_observations_have_a_safe_continuation_error():
    from core.exceptions import LLMContinuationError

    client, sdk = client_with(None)
    sdk.models.generate_content.side_effect = errors.ClientError(400, "private provider detail")
    observations = types.Content(role="user", parts=[
        types.Part(function_response=types.FunctionResponse(name="calculator", response={"value": 3}))
    ])
    with pytest.raises(LLMContinuationError, match="^Gemini rejected the tool observations\\.$"):
        client.generate([observations])
