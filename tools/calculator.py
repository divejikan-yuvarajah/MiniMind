"""Deterministic arithmetic using 28 significant decimal digits."""

from decimal import Decimal, ROUND_HALF_UP, localcontext
from statistics import median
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
        elif operation == "percentage_change":
            if values[0] == 0:
                raise ToolError("DIVISION_BY_ZERO", "Percentage change requires a nonzero original value.")
            value = (values[1] - values[0]) / values[0] * 100
        elif operation == "median":
            value = median(values)
        elif operation == "range":
            value = max(values) - min(values)
        elif operation in {"weighted_average", "dot_product"}:
            paired = [Decimal(str(v)) for v in arguments.paired_values]
            value = sum(a * b for a, b in zip(values, paired))
            if operation == "weighted_average":
                if not sum(paired):
                    raise ToolError("DIVISION_BY_ZERO", "Total weight must be positive.")
                value /= sum(paired)
        elif operation in {"variance", "standard_deviation"}:
            mean = sum(values) / len(values)
            value = sum((item - mean) ** 2 for item in values) / len(values)
            if operation == "standard_deviation":
                value = value.sqrt()
        elif operation == "discounted_price":
            value = values[0] * (100 - values[1]) / 100
        else:
            mean_magnitude = (abs(values[0]) + abs(values[1])) / 2
            if not mean_magnitude:
                raise ToolError("DIVISION_BY_ZERO", "Percentage difference needs a nonzero operand.")
            value = abs(values[0] - values[1]) / mean_magnitude * 100
        if not value.is_finite() or abs(value) > Decimal("1e24"):
            raise ToolError("NUMERIC_LIMIT_EXCEEDED", "Calculated result exceeds numeric limits.")
        if arguments.currency:
            value = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    serialized = int(value) if value == value.to_integral_value() else format(value, "f")
    return {"value": serialized}
