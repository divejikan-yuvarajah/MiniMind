"""Measured counters for a single run; partial token totals stay unknown."""

from pydantic import BaseModel


class AgentMetrics(BaseModel):
    total_duration_ms: float = 0
    llm_requests: int = 0
    tool_calls: int = 0
    successful_tool_calls: int = 0
    failed_tool_calls: int = 0
    llm_latency_ms: float = 0
    tool_execution_ms: float = 0
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    usage_complete: bool = True
    artifacts_generated: int = 0
    execution_mode: str = "balanced"
    repair_rounds: int = 0
    planning_calls: int = 0
    criteria_checked: int = 0
    criteria_verified: int = 0
    criteria_unverified: int = 0
    evidence_records: int = 0
    evidence_references_validated: int = 0
    context_bytes: int = 0
    measured_tokens: int | None = None
    estimated_tokens: int = 0
    budget_termination: str | None = None

    def add_usage(self, usage, response_number: int):
        for name in ("input_tokens", "output_tokens", "total_tokens"):
            value = getattr(usage, name, None)
            previous = getattr(self, name)
            if value is None or (response_number > 1 and previous is None):
                setattr(self, name, None)
                self.usage_complete = False
            else:
                setattr(self, name, (previous or 0) + value)
