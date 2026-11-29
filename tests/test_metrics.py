from agent.response_models import LLMUsage
from test_agent import agent, turn, call


def test_usage_totals_and_unknown_metadata():
    runner, _ = agent([turn(calls=[call(operation="sum",values=[1])], usage=LLMUsage(2,3,5)), turn("1",usage=LLMUsage(3,4,7))])
    metrics = runner.run("Work").metrics
    assert metrics.total_tokens == 12 and metrics.input_tokens == 5
    assert metrics.usage_complete and metrics.llm_latency_ms >= 0
    runner, _ = agent([turn(calls=[call(operation="sum",values=[1])], usage=LLMUsage(2,3,5)), turn("1")])
    metrics = runner.run("Work").metrics
    assert metrics.total_tokens is None and not metrics.usage_complete
