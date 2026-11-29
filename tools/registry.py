"""Immutable allowlist and SDK declarations derived from runtime schemas."""

from dataclasses import dataclass
from types import MappingProxyType
from typing import Callable
from google.genai import types
from tools.calculator import calculator
from tools.knowledge_search import search_knowledge
from tools.report_generator import generate_report
from tools.schemas import CalculatorInput, KnowledgeSearchInput, ReportGeneratorInput, StrictInput


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: type[StrictInput]
    handler: Callable


class ToolRegistry:
    def __init__(self):
        definitions = (
            ToolDefinition("calculator", "Calculate bounded numbers. Binary arithmetic uses two values; percent_of takes [percent, amount], percentage takes [base, percent], percentage_change takes [original, new].", CalculatorInput, calculator),
            ToolDefinition("search_knowledge", "Search fictional local products by query, category, price and stock; prices are in LKR.", KnowledgeSearchInput, search_knowledge),
            ToolDefinition("generate_report", "Format supplied findings as an in-memory Markdown report; no fact-checking or file writes.", ReportGeneratorInput, generate_report),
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
