"""Tool Laboratory using the same registry and dispatcher as the agent."""

import json

import streamlit as st

from agent.response_models import FunctionCallRequest
from observability.execution_trace import bounded_data
from tools.dispatcher import ToolDispatcher
from tools.registry import ToolRegistry
from ui.view_models import public_text, safe_markdown


def render_tool_preview(secret=""):
    registry = ToolRegistry()
    st.caption("Run one local tool and inspect its validated output. This uses no Gemini tokens.")
    selected = st.selectbox("Registered tool", list(registry.tools), key="minimind.lab.tool")
    definition = registry.tools[selected]
    st.subheader(public_text(selected))
    st.write(definition.description)
    st.caption(f"{definition.category.title()} · Deterministic · {definition.resource_limit} · No file writes")
    schema = definition.input_schema.model_json_schema()
    with st.expander("Input contract"):
        st.json(schema, expanded=False)
        st.caption(f"Output · {definition.output}")

    advanced = st.toggle("Advanced JSON input", key="minimind.lab.advanced")
    key = f"minimind.lab.{selected}"
    with st.form(f"{key}.form"):
        if advanced:
            raw = st.text_area("JSON arguments", value="{}", max_chars=30000, key=f"{key}.json")
            prepare = lambda: json.loads(raw)
        else:
            prepare = form_inputs(selected, schema)
        submitted = st.form_submit_button("Execute tool", type="primary")
    if submitted:
        try:
            arguments = prepare()
            if not isinstance(arguments, dict):
                raise ValueError("Expected an object")
            payload = json.dumps(arguments, allow_nan=False)
            if payload != public_text(payload, secret):
                raise ValueError("Credentials cannot be used as tool input")
            st.session_state[f"{key}.result"] = ToolDispatcher(registry).execute(
                FunctionCallRequest(selected, arguments)
            )
            st.session_state.pop(f"{key}.error", None)
        except (ValueError, OverflowError, RecursionError):
            st.session_state.pop(f"{key}.result", None)
            st.session_state[f"{key}.error"] = (
                "Enter valid JSON or numeric lists for the selected tool. Remove any credential values."
            )
    error = st.session_state.get(f"{key}.error")
    if error:
        st.error(error)
    result = st.session_state.get(f"{key}.result")
    if not result:
        return
    if not result.ok:
        st.error(f"{result.error.code} · {result.error.message}")
        st.caption(f"{result.execution_time_ms:.2f} ms")
        return
    st.success(f"Tool succeeded · {result.execution_time_ms:.2f} ms")
    if result.data.get("fictional"):
        st.caption("Fictional sample catalog")
    st.json(bounded_data({k: v for k, v in result.data.items() if k != "markdown"}, secret), expanded=False)
    if selected == "generate_report":
        content = result.data["markdown"]
        with st.expander("Preview Markdown"):
            st.markdown(safe_markdown(content, secret), unsafe_allow_html=False)
        if content == public_text(content, secret):
            st.download_button("Download manual report", content, result.data["filename"],
                               mime=result.data["mime_type"], on_click="ignore")


def tokens(value):
    return [part.strip() for part in value.split(",") if part.strip()]


def form_inputs(name, schema):
    if name == "calculator":
        operation = st.selectbox("Operation", schema["properties"]["operation"]["enum"])
        values = st.text_input("Values (JSON array)", "[125, 375]", max_chars=4000)
        paired = st.text_input("Weights or paired values (JSON array)", max_chars=4000)
        currency = st.checkbox("Round as LKR")
        return lambda: {"operation": operation, "values": json.loads(values),
                        **({"paired_values": json.loads(paired)} if paired.strip() else {}),
                        **({"currency": "LKR"} if currency else {})}
    if name == "search_knowledge":
        query = st.text_input("Search query", max_chars=100)
        categories = st.text_input("Categories, separated by commas", max_chars=500)
        match = st.selectbox("Matching", ("partial", "exact", "keywords"))
        stock = st.checkbox("In stock only")
        sort_by = st.selectbox("Sort by", ("name", "price_lkr", "stock"))
        order = st.selectbox("Sort order", ("asc", "desc"))
        limit = st.number_input("Page size", min_value=1, max_value=20, value=20)
        offset = st.number_input("Result offset", min_value=0, max_value=1000, value=0)
        minimum = st.text_input("Minimum price (optional)", max_chars=30)
        maximum = st.text_input("Maximum price (optional)", max_chars=30)
        return lambda: {"query": query, "categories": tokens(categories), "match": match,
                        "in_stock_only": stock, "sort_by": sort_by, "sort_order": order,
                        "limit": limit, "offset": offset,
                        **({"min_price": json.loads(minimum)} if minimum.strip() else {}),
                        **({"max_price": json.loads(maximum)} if maximum.strip() else {})}
    if name == "analyze_inventory":
        operation = st.selectbox("Analysis operation", schema["properties"]["operation"]["enum"])
        budget = st.text_input("Budget in whole LKR (optimization only)", max_chars=20)
        categories = st.text_input("Categories, separated by commas", max_chars=500)
        products = st.text_input("Product IDs, separated by commas", max_chars=500)
        required = st.text_input("Required IDs (optimization only)", max_chars=500)
        excluded = st.text_input("Excluded IDs (optimization only)", max_chars=500)
        return lambda: {"operation": operation, "categories": tokens(categories), "product_ids": tokens(products),
                        "required_ids": tokens(required), "excluded_ids": tokens(excluded),
                        **({"budget_lkr": json.loads(budget)} if budget.strip() else {})}
    if name == "generate_report":
        title = st.text_input("Report title", max_chars=120)
        summary = st.text_area("Summary", max_chars=1000)
        findings = st.text_area("Findings, one per line", max_chars=10000)
        calculations = st.text_area("Calculations, one per line", max_chars=10000)
        sources = st.text_area("Sources, one per line", max_chars=10000)
        return lambda: {"title": title, "summary": summary, "findings": findings.splitlines(),
                        "calculations": calculations.splitlines(), "sources": sources.splitlines()}
    return dict
