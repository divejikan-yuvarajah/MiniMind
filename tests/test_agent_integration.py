"""Opt-in live end-to-end probe; never enabled by offline test runs."""

import os
import re
import pytest
from agent.llm_client import GeminiLLMClient
from agent.orchestrator import AgentOrchestrator
from core.config import load_settings


@pytest.mark.integration
def test_live_catalog_report():
    if os.getenv("MINIMIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set MINIMIND_RUN_LIVE_TESTS=1 to authorize live Gemini requests")
    settings = load_settings()
    if not settings.is_ready:
        pytest.skip("Local Gemini credentials and model are required")
    client = GeminiLLMClient(settings)
    try:
        result = AgentOrchestrator(client, settings).run(
            "Retrieve all products from the local knowledge base. Calculate the total cost "
            "of one unit of each product, identify the cheapest and most expensive products, "
            "and generate a Markdown report containing the results, calculations and source information."
        )
    finally:
        client.close()
    assert result.status == "COMPLETED", result.error_code
    assert {o.tool_name for o in result.observations} >= {"search_knowledge", "calculator", "generate_report"}
    assert any(o.ok and o.tool_name == "calculator" and o.data.get("value") == 30500 for o in result.observations)
    assert result.artifacts
    report = result.artifacts[-1].content.lower().replace(",", "")
    assert all(value in report for value in ("30500", "3200", "8500", "wireless mouse", "mechanical keyboard", "data/products.json"))


@pytest.mark.integration
def test_live_evidence_backed_budget_report():
    if os.getenv("MINIMIND_RUN_LIVE_TESTS") != "1":
        pytest.skip("Set MINIMIND_RUN_LIVE_TESTS=1 to authorize live Gemini requests")
    settings = load_settings()
    if not settings.is_ready:
        pytest.skip("Local Gemini credentials and model are required")
    client = GeminiLLMClient(settings)
    try:
        result = AgentOrchestrator(client, settings).run(
            "With a budget of LKR 15000, maximize distinct available products, minimize cost, "
            "and generate an evidence-backed report with the total and remaining budget."
        )
    finally:
        client.close()
    assert result.status == "COMPLETED", result.error_code
    assert result.verification["status"] == "VERIFIED"
    assert any(item.tool_name == "analyze_inventory" and item.ok
               and item.data.get("total_purchase_cost_lkr") == 14200
               and item.data.get("remaining_budget_lkr") == 800 for item in result.observations)
    assert re.search(r"\b14,?200\b", result.artifacts[-1].content)
