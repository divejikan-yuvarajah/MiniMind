"""Single-request Gemini adapter. Tool execution belongs to later phases."""

import time
from collections.abc import Sequence

import httpx
from google import genai
from google.genai import errors, types

from agent.response_models import FunctionCallRequest, LLMResponse, LLMUsage
from agent.system_prompt import SYSTEM_PROMPT
from core.config import Settings
from core.exceptions import (
    LLMAuthenticationError,
    LLMContinuationError,
    LLMRateLimitError,
    LLMResponseError,
    LLMServiceError,
    LLMTimeoutError,
)


class GeminiLLMClient:
    """Generate one model turn with manually handled function requests."""

    def __init__(self, settings: Settings, sdk_client: genai.Client | None = None):
        self.settings = settings
        self.settings.require_api_ready()
        self._owns_client = sdk_client is None
        self.client = sdk_client or genai.Client(
            api_key=settings.gemini_api_key.get_secret_value(),
            http_options=types.HttpOptions(
                timeout=settings.request_timeout_seconds * 1000,
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
        )

    def generate(
        self,
        contents: str | Sequence[types.Content],
        tools: Sequence[types.Tool | types.FunctionDeclaration] | None = None,
        timeout_seconds: float | None = None,
        max_output_tokens: int | None = None,
    ) -> LLMResponse:
        """Return normalized output and the original selected model content."""
        declarations = None
        if tools:
            declarations = [
                tool if isinstance(tool, types.Tool) else types.Tool(function_declarations=[tool])
                for tool in tools
            ]
        config = types.GenerateContentConfig(
            max_output_tokens=max_output_tokens,
            http_options=types.HttpOptions(
                timeout=max(1, int(min(self.settings.request_timeout_seconds, timeout_seconds if timeout_seconds is not None else self.settings.request_timeout_seconds) * 1000)),
                retry_options=types.HttpRetryOptions(attempts=1),
            ),
            system_instruction=SYSTEM_PROMPT,
            tools=declarations,
            tool_config=types.ToolConfig(
                function_calling_config=types.FunctionCallingConfig(mode="AUTO")
            ) if declarations else None,
            automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        )
        started = time.perf_counter()
        try:
            raw = self.client.models.generate_content(
                model=self.settings.gemini_model,
                contents=contents,
                config=config,
            )
        except errors.APIError as exc:
            code = getattr(exc, "code", None)
            if code in (401, 403):
                raise LLMAuthenticationError("Gemini rejected the API credentials or permissions.") from None
            if code == 429:
                raise LLMRateLimitError("Gemini rate or quota limit reached; retry later.") from None
            if code in (408, 504):
                raise LLMTimeoutError("Gemini request timed out.") from None
            if code == 400 and not isinstance(contents, str) and contents and any(
                part.function_response is not None for part in (contents[-1].parts or [])
            ):
                raise LLMContinuationError("Gemini rejected the tool observations.") from None
            if code in (400, 404):
                raise LLMServiceError("Gemini rejected the request or configured model; check GEMINI_MODEL.") from None
            raise LLMServiceError("Gemini service request failed.") from None
        except (TimeoutError, httpx.TimeoutException):
            raise LLMTimeoutError("Gemini request timed out.") from None
        except (ConnectionError, httpx.TransportError):
            raise LLMServiceError("Could not connect to Gemini; check the network connection.") from None

        latency_ms = (time.perf_counter() - started) * 1000
        candidate = raw.candidates[0] if raw.candidates else None
        content = candidate.content if candidate else None
        finish = candidate.finish_reason if candidate else None
        finish_reason = getattr(finish, "value", str(finish)) if finish else None
        if not content or not content.parts:
            raise LLMResponseError("Gemini returned no usable response or blocked the request.")
        if finish_reason and finish_reason not in ("STOP", "FINISH_REASON_UNSPECIFIED"):
            raise LLMResponseError("Gemini did not complete the response successfully.")

        text_parts = []
        function_calls = []
        for part in content.parts:
            if part.text and not getattr(part, "thought", False):
                text_parts.append(part.text)
            call = part.function_call
            if call:
                if not call.name:
                    raise LLMResponseError("Gemini returned an invalid function request.")
                function_calls.append(
                    FunctionCallRequest(call.name, dict(call.args or {}), call.id)
                )
        text = "\n".join(text_parts).strip() or None
        if not text and not function_calls:
            raise LLMResponseError("Gemini returned no usable text or function request.")
        metadata = raw.usage_metadata
        usage = LLMUsage(
            input_tokens=metadata.prompt_token_count,
            output_tokens=metadata.candidates_token_count,
            total_tokens=metadata.total_token_count,
        ) if metadata else None
        return LLMResponse(
            text=text,
            model=raw.model_version or self.settings.gemini_model,
            latency_ms=latency_ms,
            provider_content=content,
            function_calls=function_calls,
            usage=usage,
            finish_reason=finish_reason,
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()


def function_response_content(requests, results, metadata=None) -> types.Content:
    """Return one ordered, complete batch; retain optional provider call IDs."""
    if len(requests) != len(results):
        raise ValueError("Incomplete function response batch")
    # GenerateContent uses a client-side user turn with typed functionResponse parts.
    return types.Content(role="user", parts=[
        types.Part(function_response=types.FunctionResponse(
            name=request.name, id=request.call_id,
            response={"ok": result.ok,
                      "data": ({key: value for key, value in result.data.items() if key != "markdown"}
                               if result.ok and request.name == "generate_report" else result.data),
                      "error": result.error.model_dump() if result.error else None,
                      **(metadata[index] if metadata else {})},
        )) for index, (request, result) in enumerate(zip(requests, results))
    ])
