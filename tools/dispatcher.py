"""Validate and dispatch exactly one approved request; no orchestration."""

import json
from time import perf_counter
from pydantic import ValidationError
from agent.response_models import FunctionCallRequest
from core.exceptions import ToolError
from tools.registry import ToolRegistry
from tools.schemas import ToolFailure, ToolResult


class ToolDispatcher:
    def __init__(self, registry: ToolRegistry | None = None):
        self.registry = registry if registry is not None else ToolRegistry()

    def execute(self, request: FunctionCallRequest) -> ToolResult:
        started = perf_counter()
        data = None
        error = None
        try:
            tool = self.registry.tools.get(request.name)
            if tool is None:
                raise ToolError("UNKNOWN_TOOL", "Requested tool is not registered.")
            arguments = tool.input_schema.model_validate(request.arguments)
            data = tool.handler(arguments)
            try:
                serialized = json.dumps(data, allow_nan=False, ensure_ascii=False)
            except (TypeError, ValueError):
                raise ToolError("OUTPUT_SERIALIZATION_FAILED", "Tool output is not JSON-compatible.") from None
            if len(serialized.encode("utf-8")) > 100000:
                raise ToolError("OUTPUT_LIMIT_EXCEEDED", "Tool output exceeds 100 KB.")
        except ValidationError:
            error = ToolFailure(code="INVALID_ARGUMENTS", message="Arguments do not match the tool input schema.")
        except ToolError as exc:
            error = ToolFailure(code=exc.code, message=str(exc))
        except Exception:
            error = ToolFailure(code="TOOL_EXECUTION_FAILED", message="The tool could not complete the request.")
        return ToolResult(ok=error is None, data=data if error is None else None, error=error,
                          tool_name=request.name, call_id=request.call_id,
                          execution_time_ms=(perf_counter() - started) * 1000)
