import pytest
from pydantic import ValidationError
from tools.schemas import CalculatorInput, KnowledgeSearchInput, ReportGeneratorInput, ToolResult


@pytest.mark.parametrize("values", [[], [True], ["1"], [float("nan")], [float("inf")], [10**13], [1]*101])
def test_reject_invalid_operands(values):
    with pytest.raises(ValidationError):
        CalculatorInput(operation="sum", values=values)


def test_strict_inputs_and_result_consistency():
    with pytest.raises(ValidationError):
        KnowledgeSearchInput(path=".env")
    with pytest.raises(ValidationError):
        KnowledgeSearchInput(min_price=9, max_price=1)
    with pytest.raises(ValidationError):
        ReportGeneratorInput(title=" ", summary="summary", findings=["x"])
    with pytest.raises(ValidationError):
        ToolResult(ok=True, tool_name="test", execution_time_ms=0)


@pytest.mark.parametrize("arguments", [{"sort_by":"unit_price"}, {"limit":0}, {"limit":True}, {"min_price":True}, {"min_price":float("inf")}, {"query":"x"*101}])
def test_search_input_bounds(arguments):
    with pytest.raises(ValidationError):
        KnowledgeSearchInput(**arguments)
