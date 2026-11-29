from unittest.mock import Mock
from google.genai import types
from agent.llm_client import GeminiLLMClient
from agent.response_models import FunctionCallRequest
from core.config import Settings
from tools.dispatcher import ToolDispatcher
from tools.registry import ToolRegistry


def test_mock_provider_to_real_dispatcher():
    sdk = Mock()
    sdk.models.generate_content.return_value = types.GenerateContentResponse(candidates=[types.Candidate(
        content=types.Content(role="model", parts=[types.Part(function_call=types.FunctionCall(
            name="calculator", args={"operation":"multiply", "values":[3200,3]}, id="call-1"))]), finish_reason="STOP")])
    client = GeminiLLMClient(Settings(gemini_api_key="test", gemini_model="test"), sdk)
    response = client.generate("Three mice", tools=ToolRegistry().declarations())
    result = ToolDispatcher().execute(response.function_calls[0])
    assert result.ok and result.data == {"value":9600}
    assert result.call_id == "call-1" and result.execution_time_ms >= 0
    assert '"ok":true' in result.model_dump_json()


def test_inventory_sequence():
    dispatcher = ToolDispatcher()
    products = dispatcher.execute(FunctionCallRequest("search_knowledge", {})).data["products"]
    total = dispatcher.execute(FunctionCallRequest("calculator", {"operation":"sum", "values":[p["price_lkr"] for p in products]}))
    stock = dispatcher.execute(FunctionCallRequest("calculator", {"operation":"sum", "values":[p["stock"] for p in products]}))
    assert total.data["value"] == 30500 and stock.data["value"] == 65
    report = dispatcher.execute(FunctionCallRequest("generate_report", {"title":"Inventory", "summary":"Fictional catalog", "findings":[f"Total: {total.data['value']} LKR", f"Stock: {stock.data['value']}"], "sources":["data/products.json"]}))
    assert report.ok and "30500" in report.data["markdown"] and "data/products.json" in report.data["markdown"]


def test_unknown_and_invalid_requests():
    dispatcher = ToolDispatcher()
    assert dispatcher.execute(FunctionCallRequest("execute_shell", {"command":"test"})).error.code == "UNKNOWN_TOOL"
    result = dispatcher.execute(FunctionCallRequest("search_knowledge", {"path":".env"}, "bad-1"))
    assert result.error.code == "INVALID_ARGUMENTS" and result.call_id == "bad-1"
    assert 'INVALID_ARGUMENTS' in result.model_dump_json()
