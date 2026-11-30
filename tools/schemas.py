"""Strict inputs and architecture-compatible tool results."""

import math
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ShortText = Annotated[str, Field(min_length=1, max_length=500)]
FilterText = Annotated[str, Field(min_length=1, max_length=50)]
ProductField = Literal["id", "name", "category", "price_lkr", "stock"]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CalculatorInput(StrictInput):
    operation: Literal["add", "subtract", "multiply", "divide", "sum", "average", "min", "max", "percent_of", "percentage", "percentage_change", "median", "range", "weighted_average", "dot_product", "variance", "standard_deviation", "discounted_price", "percentage_difference"]
    values: list[int | float] = Field(min_length=1, max_length=100)
    paired_values: list[int | float] | None = Field(default=None, min_length=1, max_length=100)
    currency: Literal["LKR"] | None = None

    @field_validator("values", "paired_values", mode="before")
    @classmethod
    def bounded_numbers(cls, values):
        if values is None:
            return values
        if not isinstance(values, list) or len(values) > 100:
            raise ValueError("values must be a list")
        for value in values:
            if type(value) not in (int, float) or abs(value) > 10**12 or not math.isfinite(value):
                raise ValueError("operands must be finite numbers within 1e12")
        return values

    @model_validator(mode="after")
    def operand_count(self):
        if self.operation in {"add", "subtract", "multiply", "divide", "percent_of", "percentage", "percentage_change", "discounted_price", "percentage_difference"} and len(self.values) != 2:
            raise ValueError("this operation requires exactly two operands")
        if self.operation in {"weighted_average", "dot_product"}:
            if self.paired_values is None or len(self.paired_values) != len(self.values):
                raise ValueError("paired_values must match the length of values")
        elif self.paired_values is not None:
            raise ValueError("paired_values are only for weighted_average and dot_product")
        if self.operation == "weighted_average" and any(v < 0 for v in self.paired_values):
            raise ValueError("weights must be nonnegative")
        if self.operation == "discounted_price" and (self.values[0] < 0 or not 0 <= self.values[1] <= 100):
            raise ValueError("provide a nonnegative price and a discount from 0 to 100")
        return self


class KnowledgeSearchInput(StrictInput):
    query: str = Field(default="", max_length=100)
    category: str = Field(default="", max_length=50)
    min_price: float | int | None = Field(default=None, ge=0, le=1e12, allow_inf_nan=False)
    max_price: float | int | None = Field(default=None, ge=0, le=1e12, allow_inf_nan=False)
    in_stock_only: bool = False
    sort_by: Literal["name", "price_lkr", "stock"] = "name"
    sort_order: Literal["asc", "desc"] = "asc"
    limit: int = Field(default=20, ge=1, le=20)
    offset: int = Field(default=0, ge=0, le=1000)
    match: Literal["partial", "exact", "keywords"] = "partial"
    product_ids: list[FilterText] = Field(default_factory=list, max_length=20)
    categories: list[FilterText] = Field(default_factory=list, max_length=20)
    fields: list[ProductField] | None = Field(default=None, min_length=1, max_length=5)

    @model_validator(mode="after")
    def price_order(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("minimum price exceeds maximum price")
        return self


class InventoryInput(StrictInput):
    operation: Literal["summary", "valuation", "category_breakdown", "price_statistics", "stock_analysis", "compare", "optimize_budget"]
    budget_lkr: int | None = Field(default=None, ge=0, le=10**12)
    categories: list[FilterText] = Field(default_factory=list, max_length=20)
    product_ids: list[FilterText] = Field(default_factory=list, max_length=20)
    required_ids: list[FilterText] = Field(default_factory=list, max_length=20)
    excluded_ids: list[FilterText] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def operation_fields(self):
        if self.operation == "optimize_budget":
            if self.budget_lkr is None:
                raise ValueError("budget_lkr is required for optimization")
        elif self.budget_lkr is not None or self.required_ids or self.excluded_ids:
            raise ValueError("budget and required/excluded IDs are for optimization")
        if self.operation == "compare" and len(set(self.product_ids)) < 2:
            raise ValueError("compare requires at least two product IDs")
        return self


class EvidenceClaim(StrictInput):
    evidence_id: str = Field(min_length=1, max_length=60)
    field: str = Field(min_length=1, max_length=60)
    label: ShortText
    expected: str | int | float | None = None

    @field_validator("expected")
    @classmethod
    def bounded_expected(cls, value):
        if isinstance(value, str) and len(value) > 500:
            raise ValueError("expected text must be at most 500 characters")
        if type(value) is float and not math.isfinite(value):
            raise ValueError("expected number must be finite")
        if type(value) in (int, float) and abs(value) > 10**24:
            raise ValueError("expected number exceeds the supported magnitude")
        return value


class ReportGeneratorInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=1000)
    findings: list[ShortText] = Field(default_factory=list, max_length=20)
    calculations: list[ShortText] = Field(default_factory=list, max_length=20)
    sources: list[ShortText] = Field(default_factory=list, max_length=20)
    recommendations: list[ShortText] = Field(default_factory=list, max_length=20)
    evidence_claims: list[EvidenceClaim] = Field(default_factory=list, max_length=20)
    assumptions: list[ShortText] = Field(default_factory=list, max_length=10)
    limitations: list[ShortText] = Field(default_factory=list, max_length=10)

    @model_validator(mode="after")
    def require_findings(self):
        if not self.findings and not self.evidence_claims:
            raise ValueError("provide findings or evidence_claims")
        return self

    @field_validator("title", "summary")
    @classmethod
    def nonblank(cls, value):
        if not value.strip():
            raise ValueError("must not be blank")
        return value


class Product(StrictInput):
    id: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=50)
    price_lkr: int = Field(ge=0, le=10**12)
    stock: int = Field(ge=0, le=10**9)


class ToolFailure(StrictInput):
    code: str
    message: str


class ToolResult(BaseModel):
    ok: bool
    data: dict[str, Any] | None = None
    error: ToolFailure | None = None
    tool_name: str
    execution_time_ms: float = Field(ge=0)
    call_id: str | None = None

    @model_validator(mode="after")
    def consistent(self):
        if self.ok and (self.data is None or self.error is not None):
            raise ValueError("success requires data and no error")
        if not self.ok and (self.data is not None or self.error is None):
            raise ValueError("failure requires error and no data")
        return self
