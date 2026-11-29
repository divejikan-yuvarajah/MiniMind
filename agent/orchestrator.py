"""One owner for the bounded model → tool → observation loop."""

import json
import time
from collections import Counter
from uuid import uuid4
from google.genai import types
from agent.llm_client import function_response_content
from agent.state import AgentRunResult, AgentSession, GeneratedArtifact
from core.exceptions import ConfigurationError, LLMError
from observability.execution_trace import ExecutionEvent, bounded_data, sanitize
from observability.metrics import AgentMetrics
from tools.dispatcher import ToolDispatcher
from tools.registry import ToolRegistry


class RunBoundary(Exception):
    def __init__(self, code):
        self.code = code


class AgentOrchestrator:
    def __init__(self, llm_client, settings, tool_registry=None, tool_dispatcher=None, clock=time.perf_counter):
        self.llm = llm_client
        self.settings = settings
        self.registry = tool_registry or ToolRegistry()
        self.dispatcher = tool_dispatcher or ToolDispatcher(self.registry)
        self.clock = clock

    def run(self, goal, session: AgentSession | None = None, on_event=None):
        started = self.clock()
        run_id = str(uuid4())
        metrics = AgentMetrics()
        trace, observations, artifacts = [], [], []
        status = "IDLE"
        secret = self.settings.gemini_api_key.get_secret_value()
        session = session if session is not None else AgentSession()
        repeats = Counter()

        def emit(kind, state, data=None, request=None):
            nonlocal status
            status = state
            event = ExecutionEvent(run_id=run_id, sequence=len(trace)+1,
                elapsed_ms=(self.clock()-started)*1000, event_type=kind,
                iteration=metrics.llm_requests, status=state,
                tool_name=sanitize(request.name, secret) if request else None,
                call_id=sanitize(request.call_id, secret) if request else None,
                data=bounded_data(data, secret) if data else None)
            trace.append(event)
            if on_event:
                try:
                    on_event(event.model_copy(deep=True))
                except Exception:
                    raise RunBoundary("OBSERVER_FAILED") from None

        def remaining():
            value = self.settings.max_execution_seconds - (self.clock()-started)
            if value <= 0:
                raise RunBoundary("DEADLINE_EXCEEDED")
            return value

        def finish(final_status, answer=None, reason=None, code=None):
            metrics.total_duration_ms = (self.clock()-started)*1000
            return AgentRunResult(run_id, goal if isinstance(goal, str) else "", final_status,
                answer, reason, code, trace, metrics, artifacts, observations)

        try:
            emit("RUN_STARTED", "ANALYZING")
            if not isinstance(goal, str) or not goal.strip() or len(goal) > 2000:
                raise RunBoundary("INVALID_GOAL")
            self.settings.require_api_ready()
            turn = [types.Content(role="user", parts=[types.Part(text=goal.strip())])]
            history = session.history()
            responses = 0
            while True:
                remaining()
                if metrics.llm_requests >= self.settings.max_iterations:
                    raise RunBoundary("ITERATION_LIMIT")
                metrics.llm_requests += 1
                try:
                    emit("LLM_REQUEST_STARTED", "ANALYZING")
                    timeout = min(remaining(), self.settings.request_timeout_seconds)
                except RunBoundary:
                    metrics.llm_requests -= 1
                    raise
                request_started = self.clock()
                try:
                    response = self.llm.generate(contents=list(history + turn), tools=self.registry.declarations(), timeout_seconds=timeout)
                finally:
                    metrics.llm_latency_ms += (self.clock()-request_started)*1000
                responses += 1
                metrics.add_usage(response.usage, responses)
                emit("LLM_RESPONSE_RECEIVED", "ANALYZING")
                remaining()
                if response.provider_content is None:
                    raise RunBoundary("INVALID_RESPONSE")
                turn.append(response.provider_content)
                calls = response.function_calls
                if not calls:
                    if not response.text or not response.text.strip():
                        raise RunBoundary("INVALID_RESPONSE")
                    answer = sanitize(response.text, secret) if secret and secret in response.text else response.text
                    emit("RUN_COMPLETED", "COMPLETED")
                    session.commit(turn, goal, answer)
                    return finish("COMPLETED", answer)
                if metrics.tool_calls + len(calls) > self.settings.max_tool_calls:
                    raise RunBoundary("TOOL_CALL_LIMIT")
                batch = []
                for call in calls:
                    remaining()
                    key = json.dumps([call.name, call.arguments], sort_keys=True, allow_nan=False, separators=(",", ":"))
                    if repeats[key] >= 2:
                        raise RunBoundary("REPEATED_CALL_LIMIT")
                    repeats[key] += 1
                    emit("TOOL_REQUESTED", "TOOL_SELECTED", {"arguments": call.arguments}, call)
                    emit("TOOL_EXECUTION_STARTED", "EXECUTING", request=call)
                    remaining()
                    metrics.tool_calls += 1
                    result = self.dispatcher.execute(call)
                    observations.append(result)
                    batch.append(result)
                    metrics.tool_execution_ms += result.execution_time_ms
                    metrics.successful_tool_calls += int(result.ok)
                    metrics.failed_tool_calls += int(not result.ok)
                    emit("TOOL_EXECUTION_COMPLETED" if result.ok else "TOOL_EXECUTION_FAILED", "OBSERVING",
                         {"result": result.model_dump(mode="json")}, call)
                    if call.name == "generate_report" and result.ok:
                        if len(artifacts) >= 3:
                            raise RunBoundary("ARTIFACT_LIMIT")
                        data = result.data
                        artifacts.append(GeneratedArtifact(str(uuid4()), run_id, call.call_id, len(observations)-1,
                            data["filename"], data["mime_type"], data["markdown"], data["size_bytes"]))
                        metrics.artifacts_generated += 1
                        emit("ARTIFACT_CREATED", "OBSERVING", {"filename": data["filename"]}, call)
                    remaining()
                turn.append(function_response_content(calls, batch))
                emit("OBSERVATION_ADDED", "OBSERVING", {"count": len(batch)})
        except RunBoundary as exc:
            code = exc.code
            limited = code.endswith("LIMIT") or code == "DEADLINE_EXCEEDED"
            end_status = "LIMIT_REACHED" if limited else "FAILED"
            reason = f"Task incomplete: {code.lower().replace('_', ' ')}."
        except (ConfigurationError, LLMError) as exc:
            code, end_status = type(exc).__name__, "FAILED"
            reason = "Task incomplete: configuration or Gemini request failed. Check configuration, connectivity and quota."
            metrics.usage_complete = False
            metrics.input_tokens = metrics.output_tokens = metrics.total_tokens = None
        except Exception:
            code, end_status = "EXECUTION_FAILED", "FAILED"
            reason = "Task incomplete: an unexpected execution or protocol failure occurred."
        # A failed observer is not called again during termination.
        on_event = None
        emit("LIMIT_REACHED" if end_status == "LIMIT_REACHED" else "RUN_FAILED", end_status, {"reason": reason})
        return finish(end_status, reason=reason, code=code)
