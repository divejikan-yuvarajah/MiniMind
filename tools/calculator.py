"""Deterministic arithmetic using 28 significant decimal digits."""

from decimal import Decimal, localcontext
from tools.schemas import CalculatorInput
from core.exceptions import ToolError


def calculator(arguments: CalculatorInput) -> dict:
    values = [Decimal(str(value)) for value in arguments.values]
    operation = arguments.operation
    with localcontext() as context:
        context.prec = 28
        if operation in {"sum", "add", "average"}:
            value = sum(values, Decimal(0))
            if operation == "average":
                value /= len(values)
        elif operation == "subtract":
            value = values[0] - values[1]
        elif operation == "multiply":
            value = values[0] * values[1]
        elif operation == "divide":
            if values[1] == 0:
                raise ToolError("DIVISION_BY_ZERO", "Cannot divide by zero.")
            value = values[0] / values[1]
        elif operation == "min":
            value = min(values)
        elif operation == "max":
            value = max(values)
        elif operation in {"percentage", "percent_of"}:
            value = values[0] * values[1] / 100
        else:
            if values[0] == 0:
                raise ToolError("DIVISION_BY_ZERO", "Percentage change requires a nonzero original value.")
            value = (values[1] - values[0]) / values[0] * 100
    if not value.is_finite() or abs(value) > Decimal("1e24"):
        raise ToolError("NUMERIC_LIMIT_EXCEEDED", "Calculated result exceeds numeric limits.")
    serialized = int(value) if value == value.to_integral_value() else format(value, "f")
    return {"value": serialized}
