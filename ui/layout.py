"""Native Streamlit shell and navigation."""

import streamlit as st

from core.config import load_settings
from core.exceptions import ConfigurationError
from ui.inspector import render_inspector
from ui.session_manager import DRAFT_KEY, GOAL_KEY, HISTORY_LIMIT, get_session
from ui.tool_preview import render_tool_preview
from ui.view_models import label, public_text, safe_markdown
from ui.workspace import render_message, render_workspace

PAGES = ("Workspace", "Tool Laboratory", "Run History", "Settings")


def render_app():
    session = get_session()
    try:
        settings = load_settings()
    except ConfigurationError:
        settings = None
    secret = settings.gemini_api_key.get_secret_value() if settings else ""
    model = settings.gemini_model if settings else ""
    ready = bool(settings and settings.is_ready)
    config = (session.connection.get(model, "Configured · not yet verified") if ready
              else "Configuration needs attention" if settings is None else "Gemini setup required")
    with st.sidebar:
        st.title("MiniMind")
        st.caption("Traceable Agentic Intelligence")
        page = st.radio("Navigation", PAGES, key="minimind.page")
        mode = st.selectbox("Execution mode", ("fast", "balanced", "deep"),
                            index=("fast", "balanced", "deep").index(settings.default_agent_mode if settings else "balanced"),
                            format_func=str.title, key="minimind.mode")
        with st.expander("New session"):
            st.caption("Start a new conversation. Previous runs stay in Run History.")
            st.button("Start new conversation", on_click=reset_conversation, args=(session,),
                      disabled=session.active)
        st.caption(config)
        st.caption(f"Run history · {len(session.runs)} / {HISTORY_LIMIT}")
        if session.runs and page != "Run History":
            recent = st.selectbox(
                "Recent runs", [entry.result.run_id for entry in reversed(session.runs)], index=None,
                format_func=lambda run_id: run_label(session, run_id, secret), key="minimind.recent"
            )
            if recent:
                st.button("Inspect selected run", on_click=open_history, args=(recent,))
    st.title("Intelligence Workspace" if page == "Workspace" else page)
    current = session.current[-1] if session.current else None
    execution = label(current.result.status) if current else "Idle"
    st.caption(safe_markdown(f"{model or 'No model configured'} · {mode.title()} mode · {execution} · {config}", secret))
    if page == "Workspace":
        if not ready:
            st.warning("Configure GEMINI_API_KEY and GEMINI_MODEL in your local .env. The Tool Laboratory works offline.")
        render_workspace(session, settings, mode, secret)
    elif page == "Tool Laboratory":
        render_tool_preview(secret)
    elif page == "Run History":
        render_history(session, secret)
    else:
        render_settings(session, settings, config, secret)


def reset_conversation(session):
    session.new_conversation()
    st.session_state[GOAL_KEY] = ""
    st.session_state[DRAFT_KEY] = ""


def clear_history(session):
    session.clear_history()
    st.session_state[GOAL_KEY] = ""
    st.session_state[DRAFT_KEY] = ""


def open_history(run_id):
    st.session_state["minimind.history"] = run_id
    st.session_state["minimind.page"] = "Run History"


def run_label(session, run_id, secret):
    entry = next(item for item in session.runs if item.result.run_id == run_id)
    goal = " ".join(public_text(entry.result.goal, secret).split())
    return f"{entry.started_at:%H:%M} UTC · {goal[:65]} · {run_id[:8]}"


def render_history(session, secret):
    st.caption(f"Up to {HISTORY_LIMIT} runs are kept in this browser session. History clears when the session ends.")
    if not session.runs:
        st.info("No runs recorded yet.")
        return
    ids = [entry.result.run_id for entry in reversed(session.runs)]
    if st.session_state.get("minimind.history") not in ids:
        st.session_state["minimind.history"] = ids[0]
    selected = st.selectbox("Inspect a run", ids, key="minimind.history",
                            format_func=lambda run_id: run_label(session, run_id, secret))
    entry = next(item for item in session.runs if item.result.run_id == selected)
    st.caption(f"{entry.started_at:%Y-%m-%d %H:%M UTC} · {entry.mode.title()} · {label(entry.result.status)}")
    render_message(entry, secret)
    with st.expander("Compare recorded runs"):
        picked = st.multiselect("Runs to compare", ids, max_selections=3, key="minimind.compare",
                                format_func=lambda run_id: run_label(session, run_id, secret))
        if picked:
            st.table([{
                "Run": item.result.run_id[:8], "Mode": item.mode.title(), "Status": label(item.result.status),
                "Verification": label(item.result.verification.get("status", "Unavailable")),
                "Duration": f"{item.result.metrics.total_duration_ms / 1000:.2f} s",
                "Tools": item.result.metrics.tool_calls,
                "Tokens": str(item.result.metrics.total_tokens) if item.result.metrics.total_tokens is not None else "Unknown",
                "Reports": len(item.result.artifacts),
            } for item in session.runs if item.result.run_id in picked])
    render_inspector(entry, secret, "history")


def render_settings(session, settings, config, secret):
    st.subheader("Gemini and execution limits")
    st.text(config)
    if settings:
        fields = {
            "Model": public_text(settings.gemini_model, secret) or "Not configured",
            "Credentials": "Available" if settings.gemini_api_key.get_secret_value().strip() else "Missing",
            "Default execution mode": settings.default_agent_mode.title(),
            "Model requests": settings.max_iterations, "Tool calls": settings.max_tool_calls,
            "Request timeout": f"{settings.request_timeout_seconds} s",
            "Execution deadline": f"{settings.max_execution_seconds} s",
            "Token stopping threshold": settings.max_run_tokens,
            "Output tokens per request": settings.max_output_tokens,
            "Context limit": f"{settings.max_context_bytes:,} bytes",
            "Maximum repair rounds": settings.max_repair_rounds,
        }
        st.table([{"Setting": name, "Value": str(value)} for name, value in fields.items()])
    st.caption("Set configuration in the local .env file. Use the sidebar to choose the session execution mode.")
    with st.expander("Clear session data"):
        st.warning("This clears the current conversation, recorded runs and their artifacts.")
        confirmed = st.checkbox("I want to delete this session's conversation and runs", key="minimind.confirm_clear")
        st.button("Clear conversation and run history", disabled=not confirmed or session.active,
                  on_click=clear_history, args=(session,))
