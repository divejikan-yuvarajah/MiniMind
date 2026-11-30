"""Offline evaluations with scripted Gemini decisions and real tools."""

import json

import pytest

from agent.goal import PLAN_NAME, GoalContract
from observability.replay import replay_json
from test_agent import agent, call, turn
from agent.response_models import LLMUsage
from agent.state import AgentSession
from tools.dispatcher import ToolDispatcher


def dispatch(name, **kwargs):
    return ToolDispatcher().execute(call(name, **kwargs))


@pytest.mark.parametrize("operation,values,options,value", [
    ("median", [3, 2], {}, "2.5"),
    ("range", [10, -2], {}, 12),
    ("weighted_average", [2, 8], {"paired_values": [1, 2]}, 6),
    ("dot_product", [1, 2], {"paired_values": [3, 4]}, 11),
    ("variance", [0, 4], {}, 4),
    ("standard_deviation", [0, 4], {}, 2),
    ("discounted_price", [100, 15], {}, 85),
    ("percentage_difference", [3, 5], {}, 50),
    ("divide", [2, 3], {"currency": "LKR"}, "0.67"),
])
def test_analytical_calculator(operation, values, options, value):
    assert dispatch("calculator", operation=operation, values=values, **options).data["value"] == value


def test_enhanced_search():
    result = dispatch("search_knowledge", query="  MOUSE wireless ", match="keywords", fields=["id"])
    assert result.data["products"] == [{"id": "P002"}]
    page = dispatch("search_knowledge", categories=["accessories", "audio"], limit=1, offset=1)
    assert page.data["matched_count"] == 3 and page.data["next_offset"] == 2
    assert page.data["truncated"] and not page.data["complete"]
    exact = dispatch("search_knowledge", query="wireless", match="exact", product_ids=["P002"])
    assert exact.data["products"] == []


def test_inventory_values_and_constraints():
    result = dispatch("analyze_inventory", operation="summary").data
    assert result["product_count"] == 5 and result["total_stock"] == 65
    assert result["total_purchase_cost_lkr"] == 30500
    assert result["total_inventory_value_lkr"] == 363500
    assert result["average_unit_price_lkr"] == "6100"
    assert result["cheapest"]["id"] == "P002" and result["most_expensive"]["id"] == "P001"
    result = dispatch("analyze_inventory", operation="optimize_budget", budget_lkr=15000).data
    assert [p["id"] for p in result["selected_products"]] == ["P002", "P004", "P003"]
    assert result["total_purchase_cost_lkr"] == 14200 and result["remaining_budget_lkr"] == 800
    assert all(result["constraints"].values())
    rejected = dispatch("analyze_inventory", operation="optimize_budget", budget_lkr=8000, required_ids=["P001"])
    assert rejected.error.code == "INFEASIBLE_BUDGET"
    filtered = dispatch("analyze_inventory", operation="optimize_budget", budget_lkr=8500,
                        categories=["peripherals"], excluded_ids=["P002"], required_ids=["P001"])
    assert [p["id"] for p in filtered.data["selected_products"]] == ["P001"]


@pytest.mark.parametrize("operation,goal,criteria,expected", [
    ("summary", "Retrieve all products and generate an evidence-backed report.",
     ["catalog", "report", "evidence_report"], 30500),
    ("optimize_budget", "I have LKR 15000. Maximize distinct products and generate a report.",
     ["evidence_report"], 14200),
])
def test_grounded_report_and_replay(operation, goal, criteria, expected):
    runner, llm = agent([])
    args = {"operation": operation}
    if operation == "optimize_budget":
        args["budget_lkr"] = 15000
    evidence_id = None

    def scripted(**kwargs):
        nonlocal evidence_id
        index = llm.generate.call_count
        if index == 1:
            return turn(calls=[
                call(PLAN_NAME, task_type="analysis", actions=["Analyze catalog and generate a report"],
                     criteria=[{"kind": item} for item in criteria]),
                call("analyze_inventory", **args),
            ])
        observation = kwargs["contents"][-1].parts[-1].function_response.response
        if index == 2:
            evidence_id = observation["evidence_id"]
            assert observation["data"]["total_purchase_cost_lkr"] == expected
            return turn(calls=[call("generate_report", title="Catalog analysis", summary="Fictional catalog",
                                    evidence_claims=[{"evidence_id": evidence_id, "label": "Purchase cost",
                                                      "field": "total_purchase_cost_lkr", "expected": expected}])])
        assert "markdown" not in observation["data"]
        return turn(f"The total is {expected} LKR.")

    llm.generate.side_effect = scripted
    result = runner.run(goal)
    assert result.status == "COMPLETED" and result.verification["status"] == "VERIFIED"
    assert result.plan["status"] == "COMPLETED"
    assert result.metrics.tool_calls == 2 and result.metrics.planning_calls == 1
    assert str(expected) in result.artifacts[0].content
    replay = json.loads(replay_json(result))
    assert any(edge["from"] == evidence_id and edge["kind"] == "referenced" for edge in replay["graph"]["edges"])
    assert llm.generate.call_count == 3 and len(result.observations) == 2
    assert "opaque" not in replay_json(result) and goal not in replay_json(result)
    unrelated, _ = agent([turn(calls=[call("generate_report", title="Report", summary="Demo",
                                          evidence_claims=[{"evidence_id": evidence_id, "label": "Total", "field": "total_purchase_cost_lkr"}])]),
                          turn("Evidence unavailable.")])
    assert unrelated.run("Check a reference").observations[0].error.code == "INVALID_EVIDENCE"


def test_missing_report_triggers_bounded_feedback():
    runner, llm = agent([turn("Here is your report."), turn("I made the report.")])
    result = runner.run("Generate a report")
    assert result.status == "LIMIT_REACHED" and result.error_code == "GOAL_UNVERIFIED"
    assert result.metrics.repair_rounds == 1 and not result.artifacts
    assert "incomplete checks" in llm.generate.call_args.kwargs["contents"][-1].parts[0].text


def test_measured_threshold_preserves_tool_observation():
    runner, llm = agent([turn(calls=[call(operation="sum", values=[1])], usage=LLMUsage(8999, 1, 9000))],
                        max_run_tokens=9000)
    result = runner.run("Calculate")
    assert result.error_code == "TOKEN_BUDGET_LIMIT" and result.metrics.measured_tokens == 9000
    assert result.observations[0].data["value"] == 1
    llm.generate.assert_called_once()


def test_nonfinite_input_recovers_and_known_credential_is_blocked():
    runner, _ = agent([turn(calls=[call(operation="sum", values=[float("nan")])]),
                       turn(calls=[call(operation="sum", values=[4, 5])]), turn("9")])
    result = runner.run("Add numbers")
    assert result.status == "COMPLETED"
    assert result.observations[0].error.code == "INVALID_ARGUMENTS"
    assert result.observations[1].data["value"] == 9
    assert any(event.event_type == "RECOVERY_AVAILABLE" for event in result.trace)
    result = runner.run("My key is test-secret")
    assert result.error_code == "CREDENTIAL_IN_GOAL"
    assert "test-secret" not in result.goal


def test_fast_policy_and_followup_context():
    runner, llm = agent([turn(calls=[call("search_knowledge", sort_by="price_lkr", limit=1, in_stock_only=True)]),
                         turn("The wireless mouse costs LKR 3200."),
                         turn(calls=[call(operation="multiply", values=[3200, 3])]), turn("9600 LKR")])
    session = AgentSession()
    first = runner.run("Find the cheapest product", session)
    assert first.observations[0].data["products"][0]["id"] == "P002"
    result = runner.run("Calculate the cost of three", session, mode="fast")
    assert result.observations[0].data == {"value": 9600}
    assert result.metrics.llm_requests == 2
    assert any(content.parts[0].text == "The wireless mouse costs LKR 3200."
               for content in llm.generate.call_args.kwargs["contents"] if content.parts)
    assert PLAN_NAME not in [decl.name for decl in llm.generate.call_args.kwargs["tools"]]


def test_proposal_cannot_override_explicit_budget():
    from agent.goal import ProposedPlan
    contract = GoalContract.from_goal("Maximize products with a budget of LKR 15,000", "deep")
    contract.revise(ProposedPlan(task_type="decision", criteria=[{"kind": "budget", "budget_lkr": 16000}]))
    assert [criterion.budget_lkr for criterion in contract.criteria()] == [15000]


def test_contradicted_report_value_cannot_create_artifact():
    runner, llm = agent([])

    def scripted(**kwargs):
        if llm.generate.call_count == 1:
            return turn(calls=[call("analyze_inventory", operation="summary")])
        if llm.generate.call_count == 2:
            evidence_id = kwargs["contents"][-1].parts[0].function_response.response["evidence_id"]
            return turn(calls=[call("generate_report", title="Catalog", summary="Summary", evidence_claims=[
                {"evidence_id": evidence_id, "label": "Cheapest product", "field": "cheapest.name", "expected": "Headphones"}
            ])])
        return turn("Could not verify the claim.")

    llm.generate.side_effect = scripted
    result = runner.run("Check the catalog")
    assert result.observations[-1].error.code == "CONTRADICTED_EVIDENCE"
    assert not result.artifacts
