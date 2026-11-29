"""Session-owned complete provider turns and typed run outcomes."""

from dataclasses import dataclass, field
from typing import Literal
from google.genai import types
from observability.execution_trace import ExecutionEvent
from observability.metrics import AgentMetrics
from tools.schemas import ToolResult

AgentStatus = Literal["IDLE", "ANALYZING", "TOOL_SELECTED", "EXECUTING", "OBSERVING", "COMPLETED", "FAILED", "LIMIT_REACHED"]


@dataclass
class AgentSession:
    turns: list[list[types.Content]] = field(default_factory=list, repr=False)
    chat: list[dict[str, str]] = field(default_factory=list)

    def history(self):
        return [content for turn in self.turns for content in turn]

    def commit(self, turn, goal, answer):
        self.turns.append(list(turn))
        # Keep six complete successful turns, with a 300 KB serialized cap.
        while len(self.turns) > 6 or (self.turns and sum(len(c.model_dump_json()) for t in self.turns for c in t) > 300000):
            self.turns.pop(0)
        self.chat.extend([{"role": "user", "content": goal}, {"role": "assistant", "content": answer}])
        self.chat = self.chat[-12:]

    def reset(self):
        self.turns.clear()
        self.chat.clear()


@dataclass(frozen=True)
class GeneratedArtifact:
    artifact_id: str
    run_id: str
    call_id: str | None
    observation_index: int
    filename: str
    mime_type: str
    content: str
    size_bytes: int


@dataclass
class AgentRunResult:
    run_id: str
    goal: str
    status: AgentStatus
    final_answer: str | None
    termination_reason: str | None
    error_code: str | None
    trace: list[ExecutionEvent]
    metrics: AgentMetrics
    artifacts: list[GeneratedArtifact]
    observations: list[ToolResult] = field(repr=False)
