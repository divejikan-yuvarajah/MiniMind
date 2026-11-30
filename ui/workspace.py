"""Goal submission, conversation, and recorded run selection."""

from datetime import datetime, timezone

import streamlit as st

from agent.llm_client import GeminiLLMClient
from agent.orchestrator import AgentOrchestrator
from ui.inspector import render_inspector
from ui.session_manager import DRAFT_KEY, GOAL_KEY
from ui.view_models import label, public_text, safe_markdown

EXAMPLES = {
    "Catalog report": "Analyze the product catalog and generate an evidence-backed report.",
    "LKR 15,000 budget": "With a budget of LKR 15000, maximize distinct available products and generate an evidence-backed report.",
    "Inventory value": "Calculate the total inventory value of the fictional catalog.",
    "How agents work": "Explain how an AI agent selects and uses tools.",
}


def submit_goal(session, settings, mode, goal):
    if session.active or not settings or not settings.is_ready or not goal.strip() or len(goal) > 2000:
        return
    session.active = True
    started_at = datetime.now(timezone.utc)
    client = None
    try:
        with st.status("Starting agent run", expanded=False) as progress:
            client = GeminiLLMClient(settings)
            result = AgentOrchestrator(client, settings).run(
                goal.strip(), session.agent, mode=mode,
                on_event=lambda event: progress.update(label=label(event.event_type)),
            )
            complete = result.status == "COMPLETED"
            progress.update(label="Run complete" if complete else "Run ended",
                            state="complete" if complete else "error")
            session.record(result, settings, mode, started_at)
            return True
    except Exception:
        session.connection[settings.gemini_model] = "Request failed"
        st.error("The agent could not finish this request. Check Settings and try again.")
    finally:
        try:
            if client is not None:
                client.close()
        finally:
            session.active = False


def render_workspace(session, settings, mode, secret):
    conversation, inspector = st.columns([13, 7], gap="large")
    with conversation:
        if not session.current:
            st.subheader("What would you like MiniMind to accomplish?")
            st.write("Give MiniMind a goal. Inspect its tool activity, evidence, and reports as it works through the task.")
            example = st.selectbox("Example goals", list(EXAMPLES), index=None, placeholder="Choose a starting point")
            if example:
                st.button("Use example", key="minimind.use_example", on_click=prefill, args=(example,))
        for entry in session.current:
            render_message(entry, secret)
        if GOAL_KEY not in st.session_state:
            st.session_state[GOAL_KEY] = st.session_state.get(DRAFT_KEY, "")
        goal = st.text_area("Agent goal", key=GOAL_KEY, max_chars=2000, on_change=save_draft,
                            placeholder="Give MiniMind a goal to accomplish…", height=96)
        ready = bool(settings and settings.is_ready)
        if st.button("Run agent", type="primary", key="minimind.run",
                     disabled=not ready or not goal.strip() or session.active):
            if submit_goal(session, settings, mode, goal):
                st.rerun()
        st.caption("Submitted goals go to Gemini. Product data is fictional.")
    with inspector:
        st.subheader("Agent Inspector")
        if session.current:
            render_inspector(session.current[-1], secret, "current")
        else:
            st.info("Run a goal to inspect its activity, evidence, and resource use.")
            st.caption("Model requests —   ·   Tool calls —   ·   Duration —")


def prefill(example):
    st.session_state[GOAL_KEY] = EXAMPLES[example]
    save_draft()


def save_draft():
    st.session_state[DRAFT_KEY] = st.session_state[GOAL_KEY]


def render_message(entry, secret):
    result = entry.result
    with st.chat_message("user"):
        st.text(public_text(result.goal, secret))
    with st.chat_message("assistant"):
        st.caption(f"{label(result.status)} · Run {result.run_id[:8]}")
        if result.final_answer:
            st.markdown(safe_markdown(result.final_answer, secret), unsafe_allow_html=False)
        elif result.status == "LIMIT_REACHED":
            st.warning(public_text(result.termination_reason or "Execution stopped before completion.", secret))
        else:
            st.error(public_text(result.termination_reason or "The run failed. Check Settings before retrying.", secret))
        verification = (result.verification or {}).get("status")
        if verification:
            st.caption(f"Goal checks · {label(verification)}")
