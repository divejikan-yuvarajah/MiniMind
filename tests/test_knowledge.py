import pytest
from agent.response_models import FunctionCallRequest
from tools.dispatcher import ToolDispatcher


def search(**arguments):
    return ToolDispatcher().execute(FunctionCallRequest("search_knowledge", arguments))


def test_search_filters_and_sorting(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    assert search().data["count"] == 5
    assert search(query="WIRELESS").data["products"][0]["id"] == "P002"
    assert search(query="P001").data["count"] == 1
    assert search(category="peripherals").data["count"] == 2
    assert search(category="peripherals", min_price=5000, in_stock_only=True).data["count"] == 1
    assert search(max_price=4500).data["count"] == 2
    assert search(query="unknown").data["products"] == []
    assert search(sort_by="price_lkr", limit=1).data["products"][0]["id"] == "P002"
    assert search(sort_by="price_lkr", sort_order="desc", limit=1).data["products"][0]["id"] == "P001"
    assert search(sort_by="stock", limit=1).data["matched_count"] == 5


@pytest.mark.parametrize("content", ["not-json", '[{"id":"x"}]', '[{"id":"x","name":"x","category":"x","price_lkr":1,"stock":0},{"id":"x","name":"x","category":"x","price_lkr":1,"stock":0}]'])
def test_malformed_catalog(monkeypatch, tmp_path, content):
    path = tmp_path / "catalog.json"
    path.write_text(content)
    monkeypatch.setattr("tools.knowledge_search.DATASET_PATH", path)
    assert search().error.code == "INVALID_DATASET"


def test_missing_catalog(monkeypatch, tmp_path):
    monkeypatch.setattr("tools.knowledge_search.DATASET_PATH", tmp_path / "missing")
    assert search().error.code == "DATASET_NOT_FOUND"
