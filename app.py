"""MiniMind Streamlit entry point."""

import streamlit as st

from ui.layout import render_app

st.set_page_config(page_title="MiniMind", layout="wide")
render_app()
