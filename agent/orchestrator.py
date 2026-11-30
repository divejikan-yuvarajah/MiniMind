"""One owner for the bounded model → tool → observation loop."""

import json
import re
import time
from collections import Counter
from dataclasses import asdict
from uuid import uuid4
from google.genai import types
from pydantic import ValidationError
from agent.evidence import EvidenceLedger
from agent.goal import PLAN_NAME, GoalContract, ProposedPlan, plan_declaration, verify
from agent.llm_client import function_response_content
from agent.system_prompt import SYSTEM_PROMPT
from agent.state import AgentRunResult, AgentSession, GeneratedArtifact
from core.exceptions import ConfigurationError, LLMContinuationError, LLMError
from observability.execution_trace import ExecutionEvent, bounded_data, sanitize
from observability.metrics import AgentMetrics
from tools.dispatcher import ToolDispatcher
from tools.registry import ToolRegistry
from tools.schemas import ToolFailure, ToolResult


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

    def run(self, goal, session: AgentSession | None = None, on_event=None, *, mode=None):
        started = self.clock()
        run_id = str(uuid4())
        metrics = AgentMetrics()
        trace, observations, artifacts = [], [], []
        secret = self.settings.gemini_api_key.get_secret_value()
        session = session if session is not None else AgentSession()
        repeats = Counter()
        ledger = EvidenceLedger(run_id)
        snapshot = {}
        contract = None
        verification = {}
        mode = mode or self.settings.default_agent_mode
        metrics.execution_mode = mode

        def emit(kind, state, data=None, request=None):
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
            current_verification = verify(contract, ledger, artifacts) if contract else {}
            checks = current_verification.get("checks", [])
            metrics.criteria_checked = len(checks)
            metrics.criteria_verified = sum(check["status"] == "VERIFIED" for check in checks)
            metrics.criteria_unverified = len(checks) - metrics.criteria_verified
            if final_status == "LIMIT_REACHED":
                metrics.budget_termination = code
            plan = None
            if contract and contract.proposal:
                if final_status == "COMPLETED":
                    plan_status = "BLOCKED" if contract.proposal.task_type == "clarification" else "COMPLETED"
                else:
                    plan_status = "PARTIALLY_COMPLETED" if observations else "BLOCKED"
                plan = {**sanitize(contract.proposal.model_dump(), secret), "status": plan_status}
            return AgentRunResult(
                run_id, redact_text(goal, secret) if isinstance(goal, str) else "", final_status,
                answer, reason, code, trace, metrics, artifacts, observations,
                [bounded_data(asdict(item), secret) for item in ledger.records.values()],
                current_verification, plan,
            )

        try:
            emit("RUN_STARTED", "ANALYZING")
            if not isinstance(goal, str) or not goal.strip() or len(goal) > 2000:
                raise RunBoundary("INVALID_GOAL")
            self.settings.require_api_ready()
            if redact_text(goal, secret) != goal:
                raise RunBoundary("CREDENTIAL_IN_GOAL")
            if mode not in {"fast", "balanced", "deep"}:
                raise RunBoundary("INVALID_MODE")
            contract = GoalContract.from_goal(goal, mode)
            max_requests = min(self.settings.max_iterations, 3) if mode == "fast" else self.settings.max_iterations
            max_tools = min(self.settings.max_tool_calls, 3) if mode == "fast" else self.settings.max_tool_calls
            repair_budget = min(self.settings.max_repair_rounds, {"fast": 0, "balanced": 1, "deep": 2}[mode])
            declarations = self.registry.declarations()
            if mode != "fast":
                declarations.append(plan_declaration())
            declaration_bytes = content_bytes(declarations) + len(SYSTEM_PROMPT.encode("utf-8"))
            turn = [types.Content(role="user", parts=[types.Part(text=goal.strip())])]
            responses = 0
            while True:
                remaining()
                if metrics.llm_requests >= max_requests:
                    raise RunBoundary("ITERATION_LIMIT")
                spent = (metrics.measured_tokens or 0) + metrics.estimated_tokens
                if spent >= self.settings.max_run_tokens:
                    raise RunBoundary("TOKEN_BUDGET_LIMIT")
                active_bytes = content_bytes(turn) + declaration_bytes
                if active_bytes > self.settings.max_context_bytes:
                    raise RunBoundary("CONTEXT_SIZE_LIMIT")
                history_bytes = min(self.settings.max_context_bytes, (self.settings.max_run_tokens - spent - 1) * 4)
                history = session.select_turns(goal, history_bytes - active_bytes)
                contents = history + turn
                metrics.context_bytes = content_bytes(history) + active_bytes
                estimated_input = estimate_tokens(metrics.context_bytes)
                output_limit = min(self.settings.max_output_tokens, self.settings.max_run_tokens - spent - estimated_input)
                if output_limit < 1:
                    raise RunBoundary("TOKEN_BUDGET_LIMIT")
                if any(secret and secret in item.model_dump_json() for item in contents):
                    raise RunBoundary("CREDENTIAL_IN_CONTEXT")
                metrics.llm_requests += 1
                try:
                    emit("LLM_REQUEST_STARTED", "ANALYZING")
                    timeout = min(remaining(), self.settings.request_timeout_seconds)
                except RunBoundary:
                    metrics.llm_requests -= 1
                    raise
                request_started = self.clock()
                try:
                    response = self.llm.generate(contents=contents, tools=declarations, timeout_seconds=timeout,
                                                 max_output_tokens=output_limit)
                finally:
                    metrics.llm_latency_ms += (self.clock()-request_started)*1000
                responses += 1
                metrics.add_usage(response.usage, responses)
                reported = response.usage.total_tokens if response.usage else None
                if reported is None:
                    output_bytes = content_bytes([response.provider_content]) if response.provider_content else 0
                    metrics.estimated_tokens += estimated_input + estimate_tokens(output_bytes)
                else:
                    metrics.measured_tokens = (metrics.measured_tokens or 0) + reported
                emit("LLM_RESPONSE_RECEIVED", "ANALYZING")
                remaining()
                if response.provider_content is None:
                    raise RunBoundary("INVALID_RESPONSE")
                turn.append(response.provider_content)
                calls = response.function_calls
                if not calls:
                    if not response.text or not response.text.strip():
                        raise RunBoundary("INVALID_RESPONSE")
                    answer = redact_text(response.text, secret)
                    verification = verify(contract, ledger, artifacts)
                    emit("GOAL_VERIFICATION", "ANALYZING", verification)
                    if verification["status"] not in {"VERIFIED", "NOT_APPLICABLE"}:
                        if metrics.repair_rounds >= repair_budget:
                            raise RunBoundary("GOAL_UNVERIFIED")
                        if metrics.llm_requests >= max_requests:
                            raise RunBoundary("ITERATION_LIMIT")
                        if (metrics.measured_tokens or 0) + metrics.estimated_tokens >= self.settings.max_run_tokens:
                            raise RunBoundary("TOKEN_BUDGET_LIMIT")
                        remaining()
                        metrics.repair_rounds += 1
                        contract.plan_status = "IN_PROGRESS" if contract.proposal else None
                        missing = [c for c in verification["checks"] if c["status"] != "VERIFIED"]
                        emit("REPAIR_REQUESTED", "ANALYZING", {"missing": missing})
                        turn.append(types.Content(role="user", parts=[types.Part(text=(
                            "Application verification found incomplete checks. Preserve the original user goal. "
                            "Use approved tools to address these checks or explain what remains incomplete. "
                            + json.dumps(missing)
                        ))]))
                        continue
                    emit("RUN_COMPLETED", "COMPLETED")
                    session.commit(turn, goal, answer)
                    return finish("COMPLETED", answer)
                domain_count = sum(call.name != PLAN_NAME or mode == "fast" for call in calls)
                if metrics.tool_calls + domain_count > max_tools:
                    raise RunBoundary("TOOL_CALL_LIMIT")
                batch, metadata = [], []
                for call in calls:
                    remaining()
                    if call.name == PLAN_NAME and mode != "fast":
                        started_plan = self.clock()
                        metrics.planning_calls += 1
                        if metrics.planning_calls > (3 if mode == "deep" else 2):
                            raise RunBoundary("PLAN_LIMIT")
                        try:
                            proposal = ProposedPlan.model_validate(call.arguments)
                            contract.revise(proposal)
                            emit("PLAN_" + contract.plan_status, "ANALYZING", proposal.model_dump())
                            plan_data, plan_error = {"accepted_as_proposal": True}, None
                        except ValidationError:
                            plan_data = None
                            plan_error = ToolFailure(code="INVALID_PLAN", message="Plan schema or revision allowance exceeded.")
                        batch.append(ToolResult(ok=plan_error is None, data=plan_data, error=plan_error,
                                                tool_name=call.name, call_id=call.call_id,
                                                execution_time_ms=(self.clock() - started_plan) * 1000))
                        metadata.append({})
                        continue
                    if call.name == "generate_report" and len(artifacts) >= 3:
                        raise RunBoundary("ARTIFACT_LIMIT")
                    try:
                        key = json.dumps([call.name, call.arguments], sort_keys=True, separators=(",", ":"))
                    except (ValueError, TypeError, RecursionError):
                        key = call.name
                    if redact_text(key, secret) != key:
                        raise RunBoundary("CREDENTIAL_IN_TOOL_REQUEST")
                    if repeats[key] >= 2:
                        raise RunBoundary("REPEATED_CALL_LIMIT")
                    repeats[key] += 1
                    emit("TOOL_REQUESTED", "TOOL_SELECTED", {"arguments": call.arguments}, call)
                    emit("TOOL_EXECUTION_STARTED", "EXECUTING", request=call)
                    remaining()
                    metrics.tool_calls += 1
                    if call.name == "generate_report":
                        result = self.dispatcher.execute(call, ledger=ledger)
                    elif call.name in {"search_knowledge", "analyze_inventory"}:
                        result = self.dispatcher.execute(call, snapshot=snapshot)
                    else:
                        result = self.dispatcher.execute(call)
                    observations.append(result)
                    batch.append(result)
                    record = ledger.add(result, len(observations) - 1)
                    metadata.append({"evidence_id": record.evidence_id})
                    metrics.evidence_records += 1
                    metrics.evidence_references_validated += (result.data or {}).get("verified_value_count", 0)
                    metrics.tool_execution_ms += result.execution_time_ms
                    metrics.successful_tool_calls += int(result.ok)
                    metrics.failed_tool_calls += int(not result.ok)
                    emit("TOOL_EXECUTION_COMPLETED" if result.ok else "TOOL_EXECUTION_FAILED", "OBSERVING",
                         {"result": {k: v for k, v in result.model_dump(mode="json").items() if k != "data"},
                          "observation": record.values, "evidence_id": record.evidence_id}, call)
                    if not result.ok:
                        emit("RECOVERY_AVAILABLE", "OBSERVING", {"code": result.error.code}, call)
                    if call.name == "generate_report" and result.ok:
                        data = result.data
                        content = redact_text(data["markdown"], secret)
                        artifacts.append(GeneratedArtifact(str(uuid4()), run_id, call.call_id, len(observations)-1,
                            data["filename"], data["mime_type"], content, len(content.encode("utf-8"))))
                        metrics.artifacts_generated += 1
                        emit("ARTIFACT_CREATED", "OBSERVING", {"filename": data["filename"]}, call)
                    remaining()
                turn.append(function_response_content(calls, batch, metadata))
                emit("OBSERVATION_ADDED", "OBSERVING", {"count": len(batch)})
        except RunBoundary as exc:
            code = exc.code
            limited = code.endswith("LIMIT") or code == "DEADLINE_EXCEEDED"
            end_status = "LIMIT_REACHED" if limited or code == "GOAL_UNVERIFIED" else "FAILED"
            reason = f"Task incomplete: {code.lower().replace('_', ' ')}."
        except (ConfigurationError, LLMError) as exc:
            code, end_status = type(exc).__name__, "FAILED"
            reason = "Task incomplete: configuration or Gemini request failed. Check configuration, connectivity and quota."
            if isinstance(exc, LLMContinuationError):
                reason = "Task incomplete: Gemini rejected the tool observations. Check the recorded activity before retrying."
            metrics.usage_complete = False
            metrics.input_tokens = metrics.output_tokens = metrics.total_tokens = None
        except Exception:
            code, end_status = "EXECUTION_FAILED", "FAILED"
            reason = "Task incomplete: an unexpected execution or protocol failure occurred."
        # A failed observer is not called again during termination.
        on_event = None
        emit("LIMIT_REACHED" if end_status == "LIMIT_REACHED" else "RUN_FAILED", end_status, {"reason": reason})
        return finish(end_status, reason=reason, code=code)


def content_bytes(messages):
    return sum(len(message.model_dump_json().encode("utf-8")) for message in messages)


def estimate_tokens(byte_count):
    """Local planning heuristic; provider accounting can differ."""
    return (byte_count + 3) // 4


def redact_text(text, secret):
    if secret:
        text = text.replace(secret, "[redacted]")
    return re.sub(r"AIza[\w-]{20,}", "[redacted]", text)
