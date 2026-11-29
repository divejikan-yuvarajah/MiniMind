"""Phase 1 Streamlit entry point for MiniMind."""

import streamlit as st


st.set_page_config(page_title="MiniMind", layout="wide")

st.title("MiniMind")
st.subheader("Agentic Intelligence Workspace")
st.write(
    "MiniMind is an educational project for an AI assistant that will use "
    "approved local tools to work toward user goals and show its execution trace."
)
st.info("Foundation ready — the agent has not yet been implemented.")
st.write("See the README for setup instructions and the development roadmap.")
