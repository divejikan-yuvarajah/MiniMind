"""Read-only views of recorded activity, evidence, performance and artifacts."""

import json

import streamlit as st

from observability.execution_trace import bounded_data
from observability.replay import execution_graph, replay_json
from ui.view_models import event_details, label, pipeline, public_text, safe_markdown, valid_artifact


def render_inspector(entry, secret, scope):
    result = entry.result
    key = f"minimind.{scope}.{result.run_id}"
    if result.plan:
        with st.expander("Proposed plan"):
            st.caption("Proposed interpretation of this goal. Revisions appear in recorded activity.")
            st.json(bounded_data(result.plan, secret), expanded=False)
    activity, evidence, checks, metrics, artifacts, replay = st.tabs(
        ["Activity", "Evidence", "Verification", "Metrics", "Artifacts", "Replay"]
    )
    with activity:
        st.caption("Recorded activity")
        with st.expander("Execution stages"):
            st.table(pipeline(result.trace))
        for event in result.trace:
            tool = f" · {public_text(event.tool_name, secret)}" if event.tool_name else ""
            with st.expander(f"{event.sequence:02d} · {label(event.event_type)}{tool}"):
                render_event(event, secret)
    with evidence:
        render_evidence(result, secret, key)
    with checks:
        render_verification(result)
    with metrics:
        render_metrics(entry)
    with artifacts:
        render_artifacts(result, secret, key)
    with replay:
        render_replay(result, secret, key)


def render_event(event, secret):
    st.caption(f"{label(event.status)} · Request {event.iteration} · {event.elapsed_ms / 1000:.3f} s elapsed")
    if event.call_id:
        st.text(f"Call ID: {public_text(event.call_id, secret)}")
    details = event_details(event, secret)
    if details:
        st.json(details, expanded=False)


def render_evidence(result, secret, key):
    items = result.evidence
    if not items:
        st.info("This run recorded no tool evidence.")
        return
    kinds = sorted({item["kind"] for item in items if "kind" in item})
    selected = st.multiselect("Evidence types", kinds, format_func=label, key=f"{key}.kinds")
    states = sorted({item["status"] for item in items if item.get("status")})
    status = st.multiselect("Evidence status", states, format_func=label, key=f"{key}.evidence_status")
    for item in items:
        if (selected and item.get("kind") not in selected) or (status and item.get("status") not in status):
            continue
        kind = item.get("kind", "Evidence")
        evidence_id = public_text(item.get("evidence_id", "Details bounded"), secret)
        with st.expander(f"{label(kind)} · {evidence_id}"):
            st.json(bounded_data(item, secret), expanded=False)
            if kind == "inventory":
                inventory_table(item.get("values", {}))


def inventory_table(values):
    if values.get("fictional") is True:
        st.caption("Fictional sample catalog · LKR")
    for field in ("total_purchase_cost_lkr", "remaining_budget_lkr", "total_inventory_value_lkr", "total_stock"):
        if isinstance(values.get(field), (int, float)):
            st.write(f"{label(field)} · {values[field]:,}")
    products = values.get("selected_products") or values.get("products")
    if isinstance(products, list) and products:
        st.dataframe(products, hide_index=True, width="stretch")
    if values.get("category_counts"):
        st.table([{"Category": name, "Products": count} for name, count in values["category_counts"].items()])


def render_verification(result):
    verification = result.verification
    if not verification:
        st.info("Goal verification is unavailable for this run.")
        return
    state = verification.get("status", "UNVERIFIED")
    display = {"VERIFIED": st.success, "CONTRADICTED": st.error, "NOT_APPLICABLE": st.info}
    display.get(state, st.warning)(f"Goal checks · {label(state)}")
    checks = verification.get("checks", [])
    if checks:
        st.table([{"Criterion": label(check["criterion"]), "Outcome": label(check["status"]),
                   "Budget (LKR)": check.get("budget_lkr")} for check in checks])
        verified = sum(check["status"] == "VERIFIED" for check in checks)
        st.caption(f"{verified} of {len(checks)} applicable checks verified. Narrative claims remain unverified.")
    st.caption(f"Repair rounds · {result.metrics.repair_rounds}")


def render_metrics(entry):
    metrics = entry.result.metrics
    st.metric("Total duration", f"{metrics.total_duration_ms / 1000:.2f} s")
    st.metric("Model requests", f"{metrics.llm_requests} / {entry.iteration_limit}")
    st.metric("Tool calls", f"{metrics.tool_calls} / {entry.tool_limit}")
    rows = [
        ("Successful tools", metrics.successful_tool_calls), ("Failed tools", metrics.failed_tool_calls),
        ("Repair rounds", metrics.repair_rounds), ("Generated artifacts", metrics.artifacts_generated),
        ("Model latency", f"{metrics.llm_latency_ms:.0f} ms"), ("Tool execution", f"{metrics.tool_execution_ms:.0f} ms"),
        ("Input tokens", metrics.input_tokens), ("Output tokens", metrics.output_tokens),
        ("Provider total tokens", metrics.total_tokens), ("Reported token subtotal", metrics.measured_tokens),
        ("Estimated tokens for missing usage", metrics.estimated_tokens if metrics.estimated_tokens else None),
        ("Last request context", f"{metrics.context_bytes:,} bytes"),
        ("Token stopping threshold", entry.token_threshold),
    ]
    st.table([{"Measure": name, "Value": "Unknown" if value is None else str(value)} for name, value in rows])
    st.caption("The token threshold can be exceeded by the final request because usage arrives after the response.")


def render_artifacts(result, secret, key):
    if not result.artifacts:
        st.info("No artifacts were generated in this run.")
    for artifact in result.artifacts:
        if not valid_artifact(artifact, result.run_id, secret):
            st.warning("A report could not be displayed because its metadata or content did not pass validation.")
            continue
        parents = next((item.get("parents") or [] for item in result.evidence
                        if item.get("observation_index") == artifact.observation_index
                        and item.get("kind") == "artifact"), [])
        st.text(artifact.filename)
        provenance = "Evidence references recorded" if parents else "Supplied findings"
        st.caption(f"Markdown · {artifact.size_bytes:,} bytes · Run {result.run_id[:8]} · {provenance}")
        if parents:
            st.text("Evidence: " + ", ".join(public_text(parent, secret) for parent in parents))
        with st.expander("Preview Markdown"):
            st.markdown(safe_markdown(artifact.content, secret), unsafe_allow_html=False)
        st.download_button("Download report", artifact.content, artifact.filename, mime=artifact.mime_type,
                           key=f"{key}.artifact.{artifact.artifact_id}", on_click="ignore")


def render_replay(result, secret, key):
    st.caption("Recorded execution replay")
    if not result.trace:
        st.info("This run has no recorded events.")
        return
    position_key = f"{key}.position"
    if position_key not in st.session_state:
        st.session_state[position_key] = 1
    position = st.session_state[position_key]

    def move(target):
        st.session_state[position_key] = target

    controls = st.columns(3)
    for column, title, target in zip(controls, ("Restart", "Previous", "Next"),
                                     (1, position - 1, position + 1)):
        column.button(title, key=f"{key}.{title}", on_click=move, args=(target,),
                      disabled=target == position or not 1 <= target <= len(result.trace))
    selection = st.selectbox("Jump to event", range(1, len(result.trace) + 1), key=position_key)
    event = result.trace[selection - 1]
    st.write(f"{selection} / {len(result.trace)} · {label(event.event_type)}")
    render_event(event, secret)
    st.caption(f"Recorded requests · {result.metrics.llm_requests} · Goal checks · "
               f"{label(result.verification.get('status', 'Unavailable'))}")
    with st.expander("Evidence dependency graph"):
        render_graph(result, secret)
    st.download_button("Download sanitized replay", public_text(replay_json(result), secret),
                       "minimind-replay.json", mime="application/json", key=f"{key}.replay", on_click="ignore")


def render_graph(result, secret):
    graph = execution_graph(result)
    links = [edge for edge in graph["edges"] if edge["kind"] in {"produced", "referenced"}]
    if not links:
        st.info("This run recorded no evidence relationships.")
        return
    by_id = {node["id"]: label(node["kind"]) for node in graph["nodes"]}
    identifiers = list(dict.fromkeys(item for edge in links for item in (edge["from"], edge["to"])))[:24]
    indices = {item: i for i, item in enumerate(identifiers)}
    dot = ["digraph {", 'rankdir=TB; node [shape=box, style=rounded];']
    for node, index in indices.items():
        dot.append(f"n{index} [label={json.dumps(by_id[node] + ' · ' + public_text(node, secret)[-6:])}];")
    for edge in links:
        if edge["from"] in indices and edge["to"] in indices:
            dot.append(f'n{indices[edge["from"]]} -> n{indices[edge["to"]]} [label="{edge["kind"]}"];')
    st.graphviz_chart("\n".join(dot + ["}"]))
    st.caption("Edges show recorded production and reference relationships. The graph displays up to 24 nodes.")
    st.dataframe([{"From": public_text(edge["from"], secret), "To": public_text(edge["to"], secret),
                   "Relationship": edge["kind"]} for edge in links], hide_index=True, width="stretch")
