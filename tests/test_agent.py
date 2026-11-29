"""Scripted provider turns exercise real tools; these are not live demonstrations."""

from unittest.mock import Mock
import pytest
from google.genai import types
from agent.orchestrator import AgentOrchestrator
from agent.response_models import LLMResponse, FunctionCallRequest, LLMUsage
from agent.state import AgentSession
from core.config import Settings
from core.exceptions import LLMAuthenticationError, LLMTimeoutError, LLMServiceError


def turn(text=None, calls=(), usage=None):
    parts = [types.Part(text=text)] if text else []
    parts.extend(types.Part(function_call=types.FunctionCall(name=c.name, args=c.arguments, id=c.call_id), thought_signature=b"opaque") for c in calls)
    return LLMResponse(text, "test", 1, types.Content(role="model", parts=parts), list(calls), usage)


def call(name="calculator", **arguments):
    return FunctionCallRequest(name, arguments, "call-1")


def agent(sequence, **settings):
    llm = Mock()
    llm.generate.side_effect = sequence
    config = Settings(gemini_api_key="test-secret", gemini_model="test", **settings)
    return AgentOrchestrator(llm, config), llm


def test_no_tool_and_invalid_goals():
    runner, llm = agent([turn("An agent uses tools")])
    assert runner.run(" ").error_code == "INVALID_GOAL"
    assert runner.run("x"*2001).error_code == "INVALID_GOAL"
    result = runner.run("What is an agent?")
    assert result.status == "COMPLETED" and result.metrics.llm_requests == 1
    assert result.metrics.tool_calls == 0
    assert llm.generate.call_count == 1


def test_single_tool_protocol():
    original = turn("I will calculate", [call(operation="sum", values=[1,2])])
    runner, llm = agent([original, turn("3")])
    result = runner.run("Add")
    contents = llm.generate.call_args.kwargs["contents"]
    assert contents[1] is original.provider_content
    assert contents[1].parts[1].thought_signature == b"opaque"
    response = contents[2].parts[0].function_response
    assert response.name == "calculator" and response.id == "call-1"
    assert response.response["data"]["value"] == 3
    assert result.metrics.tool_calls == 1 and result.status == "COMPLETED"
    assert llm.generate.call_args.kwargs["timeout_seconds"] <= 30


def test_multiple_calls_error_recovery_and_unknown_tool():
    runner, llm = agent([
        turn(calls=[call(operation="divide", values=[1,0]), call("execute_shell", command="x")]),
        turn(calls=[call(operation="divide", values=[4,2])]), turn("2")])
    result = runner.run("Divide")
    batch = llm.generate.call_args_list[1].kwargs["contents"][-1].parts
    assert len(batch) == 2
    assert batch[0].function_response.response["error"]["code"] == "DIVISION_BY_ZERO"
    assert batch[1].function_response.response["error"]["code"] == "UNKNOWN_TOOL"
    assert result.metrics.failed_tool_calls == 2 and result.metrics.successful_tool_calls == 1


def test_multistep_uses_observations_and_collects_actual_artifact():
    requests = [call("search_knowledge"), call(operation="sum", values=[8500,3200,6500,4500,7800]),
        call("generate_report", title="Catalog", summary="Fictional", findings=["Total 30500 LKR"], sources=["data/products.json"])]
    runner, llm = agent([*(turn(calls=[c]) for c in requests), turn("Total 30500 LKR")])
    result = runner.run("Make a report")
    assert result.status == "COMPLETED" and result.metrics.llm_requests == 4
    assert llm.generate.call_args_list[1].kwargs["contents"][-1].parts[0].function_response.response["data"]["count"] == 5
    assert llm.generate.call_args_list[2].kwargs["contents"][-1].parts[0].function_response.response["data"]["value"] == 30500
    assert result.artifacts[0].content == result.observations[2].data["markdown"]
    assert result.artifacts[0].observation_index == 2


@pytest.mark.parametrize("limits,sequence,code,dispatches", [
    ({"max_iterations":1}, [turn(calls=[call(operation="sum",values=[1])])], "ITERATION_LIMIT", 1),
    ({"max_tool_calls":1}, [turn(calls=[call(operation="sum",values=[1]),call(operation="sum",values=[2])])], "TOOL_CALL_LIMIT", 0),
    ({}, [turn(calls=[call(operation="sum",values=[1])])]*3, "REPEATED_CALL_LIMIT", 2),
])
def test_limits(limits, sequence, code, dispatches):
    runner, llm = agent(sequence, **limits)
    result = runner.run("Work")
    assert result.status == "LIMIT_REACHED" and result.error_code == code
    assert result.metrics.tool_calls == dispatches
    assert llm.generate.call_count == len(sequence)


def test_deadline_and_interrupted_history():
    runner, llm = agent([turn(calls=[call(operation="sum",values=[1])]), turn("Next")], max_execution_seconds=1)
    now = [0.0]
    runner.clock = lambda: now[0]
    def slow(**kwargs):
        now[0] += 2
        return turn(calls=[call(operation="sum",values=[1])])
    llm.generate.side_effect = slow
    session = AgentSession()
    result = runner.run("Work", session)
    assert result.error_code == "DEADLINE_EXCEEDED" and result.metrics.tool_calls == 0
    assert session.history() == []
    llm.generate.side_effect = [turn("Next")]
    runner.run("Continue", session)
    assert len(llm.generate.call_args.kwargs["contents"]) == 1


@pytest.mark.parametrize("failure", [LLMAuthenticationError("secret"), LLMTimeoutError("secret"), LLMServiceError("secret")])
def test_provider_failures(failure):
    runner, _ = agent([failure])
    result = runner.run("Work")
    assert result.status == "FAILED" and result.metrics.llm_requests == 1
    assert "secret" not in result.termination_reason


def test_callback_failure_stops_safely():
    runner, llm = agent([turn("Hi")])
    def broken(event):
        raise ValueError("observer secret")
    result = runner.run("Hi", on_event=broken)
    assert result.error_code == "OBSERVER_FAILED" and result.status == "FAILED"
    llm.generate.assert_not_called()


def test_deadline_mid_batch_preserves_observations_but_not_session():
    runner, llm = agent([turn(calls=[call(operation="sum",values=[1]), call(operation="sum",values=[2])])], max_execution_seconds=1)
    now = [0.0]
    runner.clock = lambda: now[0]
    execute = runner.dispatcher.execute
    def slow_dispatch(request):
        result = execute(request)
        now[0] += 2
        return result
    runner.dispatcher.execute = slow_dispatch
    session = AgentSession()
    result = runner.run("Work", session)
    assert result.error_code == "DEADLINE_EXCEEDED"
    assert len(result.observations) == 1 and result.metrics.tool_calls == 1
    assert not session.history() and llm.generate.call_count == 1


def test_artifact_retained_when_synthesis_budget_exhausted():
    report = call("generate_report", title="Report", summary="Supplied", findings=["Finding"])
    runner, _ = agent([turn(calls=[report])], max_iterations=1)
    result = runner.run("Work")
    assert result.status == "LIMIT_REACHED"
    assert result.artifacts[0].content == result.observations[0].data["markdown"]


def test_missing_configuration_and_invalid_response():
    runner, llm = agent([turn()])
    assert runner.run("Work").error_code == "INVALID_RESPONSE"
    runner.settings = Settings()
    before = llm.generate.call_count
    assert runner.run("Work").status == "FAILED"
    assert llm.generate.call_count == before


def test_observer_cannot_start_request_after_deadline():
    runner, llm = agent([turn("Hello")], max_execution_seconds=1)
    now = [0.0]
    runner.clock = lambda: now[0]
    def observer(event):
        if event.event_type == "LLM_REQUEST_STARTED":
            now[0] = 2
    result = runner.run("Work", on_event=observer)
    assert result.error_code == "DEADLINE_EXCEEDED" and result.metrics.llm_requests == 0
    llm.generate.assert_not_called()
