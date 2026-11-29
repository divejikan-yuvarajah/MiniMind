from observability.execution_trace import bounded_data
from test_agent import agent, turn, call


def test_trace_is_ordered_and_actual():
    runner, _ = agent([turn(calls=[call(operation="sum", values=[1,2])]), turn("3")])
    result = runner.run("Add")
    assert [e.sequence for e in result.trace] == list(range(1,len(result.trace)+1))
    assert len({e.event_id for e in result.trace}) == len(result.trace)
    assert all(e.run_id == result.run_id for e in result.trace)
    assert sum(e.event_type == "TOOL_EXECUTION_STARTED" for e in result.trace) == result.metrics.tool_calls
    assert result.trace[-1].status == "COMPLETED"
    cleaned = bounded_data({"api_key":"value", "text":"contains test-secret", "signature":"opaque"}, "test-secret")
    assert "test-secret" not in str(cleaned) and "opaque" not in str(cleaned)
