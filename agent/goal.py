"""Typed proposed plans and deterministic completion checks."""

import re
from dataclasses import dataclass, field
from typing import Literal

from google.genai import types
from pydantic import Field, model_validator

from tools.schemas import EvidenceClaim, ShortText, StrictInput
from core.exceptions import ToolError

Mode = Literal["fast", "balanced", "deep"]
CriterionKind = Literal["report", "evidence_report", "catalog", "calculation", "budget"]


class Criterion(StrictInput):
    kind: CriterionKind
    budget_lkr: int | None = Field(default=None, ge=0, le=10**12)
    claim: EvidenceClaim | None = None

    @model_validator(mode="after")
    def budget_matches_kind(self):
        if (self.kind == "budget") != (self.budget_lkr is not None):
            raise ValueError("budget_lkr is required for budget criteria only")
        return self


class ProposedPlan(StrictInput):
    task_type: Literal["conversation", "single_tool", "multi_tool", "analysis", "decision", "report", "clarification"]
    constraints: list[ShortText] = Field(default_factory=list, max_length=8)
    deliverables: list[ShortText] = Field(default_factory=list, max_length=8)
    actions: list[ShortText] = Field(default_factory=list, max_length=8)
    dependencies: list[ShortText] = Field(default_factory=list, max_length=8)
    unresolved: list[ShortText] = Field(default_factory=list, max_length=8)
    criteria: list[Criterion] = Field(default_factory=list, max_length=8)


PLAN_NAME = "propose_goal_contract"


def plan_declaration():
    return types.FunctionDeclaration(name=PLAN_NAME, description=(
        "Propose a concise operational plan for complex goals, optionally alongside domain calls. "
        "Preserve user constraints and list observable criteria. Use only when useful. "
        "Do not include private reasoning."
    ), parameters_json_schema=ProposedPlan.model_json_schema())


@dataclass
class GoalContract:
    goal: str
    mode: Mode
    required: list[Criterion] = field(default_factory=list)
    proposal: ProposedPlan | None = None
    plan_status: str | None = None

    @classmethod
    def from_goal(cls, goal, mode):
        required = []
        # Narrow fail-safe checks for explicit deliverables. The optional model
        # proposal handles semantic interpretation beyond these surface forms.
        if re.search(r"\b(?:generate|create|write|make|produce)\s+(?:me\s+)?(?:an?\s+|the\s+)?(?:[\w-]+\s+){0,2}report\b", goal, re.I):
            required.append(Criterion(kind="report"))
            if re.search(r"\bevidence[- ]backed\b", goal, re.I):
                required.append(Criterion(kind="evidence_report"))
        budget = re.search(r"\bLKR\s*([0-9]+(?:,[0-9]{3})*)(?![\d.,])", goal, re.I)
        if budget and re.search(r"\b(?:budget|maximize|afford)\b", goal, re.I):
            amount = int(budget[1].replace(",", ""))
            if amount <= 10**12:
                required.append(Criterion(kind="budget", budget_lkr=amount))
        return cls(goal, mode, required)

    def revise(self, proposal):
        self.plan_status = "REVISED" if self.proposal else "PROPOSED"
        self.proposal = proposal

    def criteria(self):
        proposed = self.proposal.criteria if self.proposal else []
        # A proposed budget cannot override an explicitly captured limit.
        if any(item.kind == "budget" for item in self.required):
            proposed = [item for item in proposed if item.kind != "budget"]
        return list({item.model_dump_json(): item for item in self.required + proposed}.values())


def verify(contract, ledger, artifacts):
    records = list(ledger.records.values())
    checks = []
    for criterion in contract.criteria():
        state = "UNVERIFIED"
        if criterion.kind == "report":
            passed = bool(artifacts)
        elif criterion.kind == "evidence_report":
            artifact_indexes = {item.observation_index for item in artifacts}
            passed = any(r.kind == "artifact" and r.observation_index in artifact_indexes
                         and bool(r.parents) and all(parent in ledger.records for parent in r.parents)
                         for r in records)
        elif criterion.kind == "budget":
            candidates = [r.values for r in records if r.kind == "inventory"
                          and r.values.get("operation") == "optimize_budget"
                          and r.values.get("budget_lkr") == criterion.budget_lkr]
            passed = bool(candidates) and verify_purchase(candidates[-1], criterion.budget_lkr)
        elif criterion.kind == "catalog":
            passed = any(r.kind in {"catalog", "inventory"} and r.source == "data/products.json"
                         for r in records)
        else:
            passed = any(r.kind == "calculation" for r in records)
        if criterion.claim:
            try:
                ledger.resolve(criterion.claim)
            except ToolError as exc:
                passed = False
                if exc.code == "CONTRADICTED_EVIDENCE":
                    state = "CONTRADICTED"
        checks.append({"criterion": criterion.kind, "status": "VERIFIED" if passed else state,
                       "budget_lkr": criterion.budget_lkr})
    count = sum(item["status"] == "VERIFIED" for item in checks)
    if not checks:
        status = "NOT_APPLICABLE"
    elif any(item["status"] == "CONTRADICTED" for item in checks):
        status = "CONTRADICTED"
    else:
        status = "VERIFIED" if count == len(checks) else "PARTIALLY_VERIFIED" if count else "UNVERIFIED"
    return {"status": status, "checks": checks, "coverage": count / len(checks) if checks else None,
            "narrative_claims": "UNVERIFIED"}


def verify_purchase(result, budget):
    products = result["selected_products"]
    actual_cost = sum(product["price_lkr"] * product["quantity"] for product in products)
    return (
        result["optimal"] is True
        and all(result["constraints"].values())
        and actual_cost == result["total_purchase_cost_lkr"] <= budget
        and budget - actual_cost == result["remaining_budget_lkr"]
        and len(products) == len({product["id"] for product in products}) == result["distinct_product_count"]
        and all(product["quantity"] == 1 and product["stock"] > 0 for product in products)
    )
