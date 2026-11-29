"""Phase 2 Streamlit preview of a single Gemini model request."""

import streamlit as st

from agent.llm_client import GeminiLLMClient
from core.config import load_settings
from core.exceptions import ConfigurationError, LLMError


st.set_page_config(page_title="MiniMind", layout="wide")
st.title("MiniMind")
st.subheader("Agentic Intelligence Workspace")
st.caption("Phase 04 — Agent Architecture")
st.write("MiniMind is an educational project for a tool-using AI assistant.")
st.info("LLM Integration — Development Preview. The bounded agent and manual tool previews are available below.")

try:
    settings = load_settings()
except ConfigurationError as exc:
    st.error(str(exc))
    st.stop()

if st.session_state.get("llm_model") != settings.gemini_model:
    st.session_state.llm_model = settings.gemini_model
    st.session_state.llm_verified = False
    st.session_state.llm_result = None
    st.session_state.llm_error = None

st.write(f"Configured model: {settings.gemini_model or 'Not selected'}")
if not settings.is_ready:
    st.warning("Gemini credentials or model missing. Configure GEMINI_API_KEY and GEMINI_MODEL in .env.")
elif st.session_state.get("llm_verified"):
    st.success("Gemini communication verified in this session.")
elif st.session_state.get("llm_error"):
    st.error("Gemini request failed; see the error below.")
else:
    st.info("Gemini configured; connection not verified yet.")

prompt = st.text_area("Prompt", placeholder="Ask a short question for the Gemini preview")
if st.button("Send to Gemini", disabled=not settings.is_ready or not prompt.strip()):
    client = None
    try:
        with st.spinner("Waiting for Gemini response..."):
            client = GeminiLLMClient(settings)
            result = client.generate(prompt.strip())
        st.session_state.llm_verified = True
        st.session_state.llm_result = result
        st.session_state.llm_error = None
    except (ConfigurationError, LLMError) as exc:
        st.session_state.llm_verified = False
        st.session_state.llm_result = None
        st.session_state.llm_error = str(exc)
    finally:
        if client is not None:
            client.close()

if st.session_state.get("llm_error"):
    st.error(st.session_state.llm_error)
result = st.session_state.get("llm_result")
if result:
    st.write(result.text or "Gemini requested a function. No tools are connected in this preview.")
    st.caption(f"Model: {result.model} · Request latency: {result.latency_ms:.0f} ms")
    if result.usage:
        st.caption(
            f"Tokens — input: {result.usage.input_tokens if result.usage.input_tokens is not None else 'unknown'}, "
            f"output: {result.usage.output_tokens if result.usage.output_tokens is not None else 'unknown'}, "
            f"total: {result.usage.total_tokens if result.usage.total_tokens is not None else 'unknown'}"
        )
st.caption("Submitted prompts are sent to the external Gemini API and may incur usage charges. See README.")

from ui.tool_preview import render_tool_preview

render_tool_preview()

from ui.agent_preview import render_agent_preview

render_agent_preview(settings)
