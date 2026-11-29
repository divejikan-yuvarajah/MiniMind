"""Strict inputs and architecture-compatible tool results."""

import math
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

ShortText = Annotated[str, Field(min_length=1, max_length=500)]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CalculatorInput(StrictInput):
    operation: Literal["add", "subtract", "multiply", "divide", "sum", "average", "min", "max", "percent_of", "percentage", "percentage_change"]
    values: list[int | float] = Field(min_length=1, max_length=100)

    @field_validator("values", mode="before")
    @classmethod
    def bounded_numbers(cls, values):
        if not isinstance(values, list):
            raise ValueError("values must be a list")
        for value in values:
            if type(value) not in (int, float) or not math.isfinite(value) or abs(value) > 1e12:
                raise ValueError("operands must be finite numbers within 1e12")
        return values

    @model_validator(mode="after")
    def operand_count(self):
        if self.operation in {"add", "subtract", "multiply", "divide", "percent_of", "percentage", "percentage_change"} and len(self.values) != 2:
            raise ValueError("this operation requires exactly two operands")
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

    @model_validator(mode="after")
    def price_order(self):
        if self.min_price is not None and self.max_price is not None and self.min_price > self.max_price:
            raise ValueError("minimum price exceeds maximum price")
        return self


class ReportGeneratorInput(StrictInput):
    title: str = Field(min_length=1, max_length=120)
    summary: str = Field(min_length=1, max_length=1000)
    findings: list[ShortText] = Field(min_length=1, max_length=20)
    calculations: list[ShortText] = Field(default_factory=list, max_length=20)
    sources: list[ShortText] = Field(default_factory=list, max_length=20)
    recommendations: list[ShortText] = Field(default_factory=list, max_length=20)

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
