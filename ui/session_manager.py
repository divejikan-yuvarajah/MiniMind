"""Session-owned UI records; provider history stays in AgentSession."""

from dataclasses import dataclass, field
from datetime import datetime, timezone

import streamlit as st

from agent.state import AgentRunResult, AgentSession

HISTORY_LIMIT = 12
STATE_KEY = "minimind.workspace.v1"
GOAL_KEY = "minimind.goal"
DRAFT_KEY = "minimind.goal_draft"


@dataclass(frozen=True)
class RunEntry:
    result: AgentRunResult
    started_at: datetime
    model: str
    mode: str
    iteration_limit: int
    tool_limit: int
    token_threshold: int


@dataclass
class WorkspaceSession:
    agent: AgentSession = field(default_factory=AgentSession)
    runs: list[RunEntry] = field(default_factory=list)
    current_ids: list[str] = field(default_factory=list)
    active: bool = False
    connection: dict[str, str] = field(default_factory=dict)

    @property
    def current(self):
        return [entry for entry in self.runs if entry.result.run_id in self.current_ids]

    def record(self, result, settings, mode, started_at):
        entry = RunEntry(
            result, started_at, settings.gemini_model, mode,
            min(3, settings.max_iterations) if mode == "fast" else settings.max_iterations,
            min(3, settings.max_tool_calls) if mode == "fast" else settings.max_tool_calls,
            settings.max_run_tokens,
        )
        self.runs = (self.runs + [entry])[-HISTORY_LIMIT:]
        self.current_ids = [item.result.run_id for item in self.current] + [result.run_id]
        if (result.error_code or "").startswith("LLM"):
            self.connection[entry.model] = "Request failed"
        elif any(event.event_type == "LLM_RESPONSE_RECEIVED" for event in result.trace):
            self.connection[entry.model] = "Response received"

    def new_conversation(self):
        self.agent.reset()
        self.current_ids.clear()

    def clear_history(self):
        self.new_conversation()
        self.runs.clear()


def get_session():
    session = st.session_state.get(STATE_KEY)
    if not isinstance(session, WorkspaceSession):
        session = WorkspaceSession()
        st.session_state[STATE_KEY] = session
    return session
