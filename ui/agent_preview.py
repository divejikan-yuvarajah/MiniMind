"""Minimal completed-run preview for the real bounded orchestrator."""

import streamlit as st
from agent.llm_client import GeminiLLMClient
from agent.orchestrator import AgentOrchestrator
from agent.state import AgentSession
from core.exceptions import MiniMindError
from observability.replay import replay_json


def render_agent_preview(settings):
    st.subheader("Agent Architecture — Development Preview")
    if "agent_session" not in st.session_state:
        st.session_state.agent_session = AgentSession()
    if st.button("New agent session"):
        st.session_state.agent_session.reset()
        st.session_state.agent_result = None
    goal = st.text_area("Agent goal", max_chars=2000)
    modes = ("fast", "balanced", "deep")
    mode = st.selectbox("Execution mode", modes, index=modes.index(settings.default_agent_mode))
    if st.button("Run agent", disabled=not settings.is_ready or not goal.strip()):
        st.session_state.agent_result = None
        client = None
        try:
            client = GeminiLLMClient(settings)
            with st.spinner("Agent running within configured limits..."):
                st.session_state.agent_result = AgentOrchestrator(client, settings).run(
                    goal, st.session_state.agent_session, mode=mode
                )
        except MiniMindError:
            st.error("Agent could not start. Check Gemini configuration.")
        finally:
            if client:
                client.close()
    for message in st.session_state.agent_session.chat:
        with st.chat_message(message["role"]):
            st.text(message["content"])
    result = st.session_state.get("agent_result")
    if result:
        st.write(f"Execution status: {result.status}")
        if result.status != "COMPLETED":
            st.warning(result.termination_reason)
        st.json(result.metrics.model_dump())
        if result.plan:
            with st.expander("Proposed plan"):
                st.json(result.plan)
        with st.expander("Goal verification"):
            st.json(result.verification)
        with st.expander("Evidence records"):
            st.json(result.evidence)
        st.download_button("Download sanitized replay", replay_json(result), "minimind-replay.json",
                           mime="application/json")
        for event in result.trace:
            with st.expander(f"{event.sequence}. {event.event_type} — {event.status}"):
                st.json(event.model_dump(mode="json"))
        for artifact in result.artifacts:
            st.markdown(artifact.content, unsafe_allow_html=False)
            st.download_button("Download agent report", artifact.content, artifact.filename,
                               mime=artifact.mime_type, key=artifact.artifact_id)
