from agent.response_models import FunctionCallRequest
from tools.dispatcher import ToolDispatcher


def test_report_is_safe_deterministic_and_in_memory(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    request = FunctionCallRequest("generate_report", {"title":"../../report <script>", "summary":"සිංහල summary",
        "findings":["Five sample products"], "calculations":["Total | 30500 LKR"],
        "sources":["data/products.json"], "recommendations":["Check prices"]})
    first = ToolDispatcher().execute(request)
    second = ToolDispatcher().execute(request)
    assert first.ok and first.data == second.data
    assert first.data["filename"] == "minimind_report.md"
    markdown = first.data["markdown"]
    assert "<script>" not in markdown
    assert "## Calculations" in markdown and "## Sources" in markdown
    assert "fictional" in markdown
    assert first.data["size_bytes"] == len(markdown.encode("utf-8"))
    assert list(tmp_path.iterdir()) == []


def test_report_output_limit():
    result = ToolDispatcher().execute(FunctionCallRequest("generate_report", {
        "title":"x", "summary":"x", "findings":["x"*500]*20,
        "calculations":["x"*500]*20, "sources":["x"*500]*20}))
    assert result.error.code == "OUTPUT_LIMIT_EXCEEDED"
