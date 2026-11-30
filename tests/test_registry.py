import pytest
from tools.registry import ToolRegistry


def test_registry_and_sdk_declarations_match():
    registry = ToolRegistry()
    assert set(registry.tools) == {"calculator", "search_knowledge", "generate_report", "analyze_inventory"}
    for declaration in registry.declarations():
        assert declaration.parameters_json_schema == registry.tools[declaration.name].input_schema.model_json_schema()
    with pytest.raises(TypeError):
        registry.tools["shell"] = None
