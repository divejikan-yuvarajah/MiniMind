"""Observations available as evidence only within the run that produced them."""

from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from core.exceptions import ToolError
from tools.schemas import ToolResult


@dataclass(frozen=True)
class EvidenceRecord:
    evidence_id: str
    run_id: str
    tool_name: str
    call_id: str | None
    observation_index: int
    kind: str
    values: dict
    source: str | None
    dataset_version: str | None
    parents: tuple[str, ...]
    status: str


@dataclass
class EvidenceLedger:
    run_id: str
    records: dict[str, EvidenceRecord] = field(default_factory=dict)

    def add(self, result: ToolResult, index: int) -> EvidenceRecord:
        data = dict(result.data or {})
        data.pop("markdown", None)
        kind = {"calculator": "calculation", "search_knowledge": "catalog",
                "analyze_inventory": "inventory", "generate_report": "artifact"}.get(result.tool_name)
        record = EvidenceRecord(
            "E-" + uuid4().hex, self.run_id, result.tool_name, result.call_id, index,
            kind if result.ok else "tool_failure", data if result.ok else {"code": result.error.code},
            data.get("source"), data.get("dataset_version"), tuple(data.get("evidence_ids", [])),
            "OBSERVED" if result.ok else "FAILED",
        )
        self.records[record.evidence_id] = record
        return record

    def resolve(self, claim):
        record = self.records.get(claim.evidence_id)
        if record is None or record.run_id != self.run_id or record.kind not in {"catalog", "calculation", "inventory"}:
            raise ToolError("INVALID_EVIDENCE", "Reference a successful observation from this run.")
        value = record.values
        for key in claim.field.split("."):
            value = value.get(key) if isinstance(value, dict) else None
        if value is None or type(value) not in (str, int, float):
            raise ToolError("INVALID_EVIDENCE_FIELD", "Reference an observed scalar field.")
        if claim.expected is not None and not equal_value(claim.expected, value):
            raise ToolError("CONTRADICTED_EVIDENCE", "The supplied value differs from the observation.")
        return record, value


def equal_value(left, right):
    if left == right:
        return True
    try:
        a, b = Decimal(str(left)), Decimal(str(right))
        return a.is_finite() and b.is_finite() and a == b
    except InvalidOperation:
        return False
