import pytest
from agent.response_models import FunctionCallRequest
from tools.dispatcher import ToolDispatcher


@pytest.mark.parametrize("operation,values,expected", [
    ("add", [1,2], 3), ("subtract", [1,2], -1), ("multiply", [3,4], 12),
    ("divide", [10,4], "2.5"), ("sum", [8500,3200,6500,4500,7800], 30500),
    ("average", [1,2,3], 2), ("min", [-3,0,1], -3), ("max", [0,8], 8),
    ("percentage", [15000,10], 1500), ("percent_of", [10,200], 20),
    ("percentage_change", [100,125], 25), ("sum", [0.1,0.2], "0.3"),
])
def test_operations(operation, values, expected):
    result = ToolDispatcher().execute(FunctionCallRequest("calculator", {"operation":operation,"values":values}))
    assert result.ok and result.data["value"] == expected


@pytest.mark.parametrize("operation,values,code", [("divide", [1,0], "DIVISION_BY_ZERO"),
    ("percentage_change", [0,10], "DIVISION_BY_ZERO"), ("exec", [1,2], "INVALID_ARGUMENTS"),
    ("add", [1,2,3], "INVALID_ARGUMENTS")])
def test_errors(operation, values, code):
    result = ToolDispatcher().execute(FunctionCallRequest("calculator", {"operation":operation,"values":values}))
    assert not result.ok and result.error.code == code
