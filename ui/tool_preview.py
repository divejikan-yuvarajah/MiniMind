"""Manual verification UI for the real tool dispatcher."""

import json
import streamlit as st
from agent.response_models import FunctionCallRequest
from tools.dispatcher import ToolDispatcher
from tools.registry import ToolRegistry


def render_tool_preview():
    st.subheader("Tool Development — Development Preview")
    st.caption("Manual tool verification. Select and execute one tool; no autonomous planning occurs.")
    registry = ToolRegistry()
    st.write(f"Registered tools: {len(registry.tools)}")
    selected = st.selectbox("Tool", list(registry.tools))
    definition = registry.tools[selected]
    st.write(definition.description)
    with st.expander("Input requirements"):
        st.json(definition.input_schema.model_json_schema())
    arguments = st.text_area("JSON arguments", value='{"operation":"sum","values":[125,375]}', max_chars=30000)
    if st.button("Execute selected tool"):
        try:
            parsed = json.loads(arguments)
            if not isinstance(parsed, dict):
                raise ValueError("Expected a JSON object")
            st.session_state.tool_result = ToolDispatcher(registry).execute(FunctionCallRequest(selected, parsed))
        except ValueError:
            st.session_state.tool_result = None
            st.error("Enter a valid JSON object.")
    result = st.session_state.get("tool_result")
    if result:
        st.json(result.model_dump(mode="json"))
        if result.ok:
            st.success(f"{result.tool_name} succeeded in {result.execution_time_ms:.2f} ms")
        else:
            st.error(result.error.message)
        if result.ok and result.tool_name == "generate_report":
            st.markdown(result.data["markdown"], unsafe_allow_html=False)
            st.caption(f"{result.data['filename']} · {result.data['size_bytes']} bytes")
            st.download_button("Download Markdown", result.data["markdown"], result.data["filename"], mime="text/markdown")
