"""Immutable allowlist and SDK declarations derived from runtime schemas."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable
from google.genai import types
from tools.calculator import calculator
from tools.knowledge_search import search_knowledge
from tools.inventory_analysis import analyze_inventory
from tools.report_generator import generate_report
from tools.schemas import CalculatorInput, InventoryInput, KnowledgeSearchInput, ReportGeneratorInput, StrictInput


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: type[StrictInput]
    handler: Callable
    category: str
    output: str
    resource_limit: str
    deterministic: bool = True
    writes_files: bool = False


class ToolRegistry:
    def __init__(self):
        definitions = (
            ToolDefinition("calculator", "Calculate bounded numbers. percent_of takes [percent, amount]; percentage takes [base, percent]; percentage_change takes [original, new]; discounted_price takes [price, discount percent]; weighted_average uses paired_values as weights.", CalculatorInput, calculator, "calculation", "value", "100 operands per collection"),
            ToolDefinition("search_knowledge", "Search fictional local products by query, category, price and stock; prices are in LKR.", KnowledgeSearchInput, search_knowledge, "catalog", "product records and page metadata", "20 records per page"),
            ToolDefinition("analyze_inventory", "Analyze local stock, prices, and products or optimize a one-unit-per-product budget in LKR.", InventoryInput, analyze_inventory, "inventory", "analytics or optimal basket", "1,000 catalog records"),
            ToolDefinition("generate_report", "Create an in-memory Markdown report. evidence_claims reference prior observation IDs and scalar output fields.", ReportGeneratorInput, generate_report, "artifact", "Markdown artifact and evidence references", "20,000 characters"),
        )
        self.tools = MappingProxyType({tool.name: tool for tool in definitions})
        if len(self.tools) != len(definitions):
            raise ValueError("Duplicate tool names are not allowed")

    def declarations(self) -> list[types.FunctionDeclaration]:
        return [types.FunctionDeclaration(name=tool.name, description=tool.description,
                parameters_json_schema=tool.input_schema.model_json_schema()) for tool in self.tools.values()]


def create_default_registry() -> ToolRegistry:
    """Build the application-controlled allowlist for a run."""
    return ToolRegistry()
